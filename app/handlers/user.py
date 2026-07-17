from __future__ import annotations

import html
import logging
from datetime import datetime
from typing import Awaitable, Callable

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.database.models import AdminRecipient, Question, TestAttempt, User, UserAnswer
from app.database.session import SessionLocal
from app.keyboards import (
    additional_phone_keyboard,
    answer_keyboard,
    confirm_registration_keyboard,
    main_menu,
    phone_keyboard,
)
from app.services.validators import normalize_phone, parse_birth_date, validate_full_name
from app.states import RegistrationStates

router = Router(name="user")
logger = logging.getLogger(__name__)


def option_text(question: Question, option: str) -> str:
    values = {
        "A": question.option_a,
        "B": question.option_b,
        "C": question.option_c,
        "D": question.option_d,
    }
    return values.get(option, "Noma’lum javob")


def split_telegram_text(text: str, limit: int = 3800) -> list[str]:
    """Split a long HTML message by lines without exceeding Telegram limits."""
    chunks: list[str] = []
    current: list[str] = []
    current_length = 0

    for line in text.splitlines():
        line_length = len(line) + 1
        if current and current_length + line_length > limit:
            chunks.append("\n".join(current))
            current = []
            current_length = 0
        current.append(line)
        current_length += line_length

    if current:
        chunks.append("\n".join(current))
    return chunks


async def notify_admins_about_result(
    bot,
    *,
    user: User,
    attempt: TestAttempt,
    answer_rows: list[tuple[UserAnswer, Question]],
) -> None:
    # Login va parol bilan admin panelga muvaffaqiyatli kirgan barcha
    # adminlar AdminRecipient jadvalida saqlanadi. Natija ularning
    # barchasiga yuboriladi; .env ichida Telegram ID yozish shart emas.
    async with SessionLocal() as session:
        saved_admin_ids = await session.scalars(
            select(AdminRecipient.telegram_id).order_by(AdminRecipient.id)
        )
        admin_ids = set(saved_admin_ids.all())

    if not admin_ids:
        logger.warning(
            "No saved admin recipient exists. At least one admin must "
            "log in through the Admin button before results can be sent."
        )
        return

    username = f"@{html.escape(user.username)}" if user.username else "Mavjud emas"
    birth_date = user.birth_date.strftime("%d.%m.%Y")
    finished_at = (
        attempt.finished_at.strftime("%d.%m.%Y %H:%M")
        if attempt.finished_at
        else "—"
    )
    summary = (
        "🔔 <b>Yangi test natijasi</b>\n\n"
        f"👤 Ism-familiya: {html.escape(user.full_name)}\n"
        f"🆔 Telegram ID: <code>{user.telegram_id}</code>\n"
        f"🔗 Username: {username}\n"
        f"📅 Tug‘ilgan sana: {birth_date}\n"
        f"📱 Asosiy telefon: <code>{html.escape(user.primary_phone)}</code>\n"
        f"☎️ Qo‘shimcha telefon: <code>{html.escape(user.additional_phone or '—')}</code>\n\n"
        f"✅ To‘g‘ri javoblar: {attempt.correct_answers} ta\n"
        f"❌ Noto‘g‘ri javoblar: {attempt.wrong_answers} ta\n"
        f"📋 Jami savollar: {attempt.total_questions} ta\n"
        f"📊 Natija: {attempt.correct_answers}/{attempt.total_questions}\n"
        f"📈 Foiz: {attempt.percentage:.1f}%\n"
        f"⏱ Tugagan vaqt: {finished_at}"
    )

    answer_lines = [
        "📝 <b>Foydalanuvchining test javoblari</b>",
        f"👤 {html.escape(user.full_name)}",
        "",
    ]
    for index, (answer, question) in enumerate(answer_rows, start=1):
        mark = "✅" if answer.is_correct else "❌"
        selected_text = option_text(question, answer.selected_option)
        answer_lines.extend(
            [
                f"<b>{index}. {html.escape(question.text)}</b>",
                f"{mark} Tanlangan: {answer.selected_option}) {html.escape(selected_text)}",
                f"🔑 To‘g‘ri javob: {question.correct_option}) "
                f"{html.escape(option_text(question, question.correct_option))}",
                "",
            ]
        )
    answer_text = "\n".join(answer_lines).strip()

    for admin_id in admin_ids:
        try:
            await bot.send_message(admin_id, summary)
            for chunk in split_telegram_text(answer_text):
                await bot.send_message(admin_id, chunk)
        except Exception:
            logger.exception(
                "Could not send test result to admin Telegram ID %s",
                admin_id,
            )


async def get_user(telegram_id: int) -> User | None:
    async with SessionLocal() as session:
        return await session.scalar(
            select(User)
            .where(User.telegram_id == telegram_id)
            .options(selectinload(User.attempt))
        )


@router.message(CommandStart())
async def start_handler(message: Message, state: FSMContext) -> None:
    await state.clear()
    user = await get_user(message.from_user.id)
    if user and user.test_completed and user.attempt:
        await message.answer(
            "🎉 <b>Test muvaffaqiyatli tugadi!</b>",
            reply_markup=main_menu(),
        )
        return

    if user:
        await message.answer(
            "🧠 Siz ro‘yxatdan o‘tgansiz. Test qolgan joyidan davom etadi.",
            reply_markup=ReplyKeyboardRemove(),
        )
        await start_or_resume_test(message.from_user.id, message.answer)
        return

    await message.answer(
        "Assalomu alaykum! Test uchun botga xush kelibsiz.",
        reply_markup=main_menu(),
    )


@router.message(Command("cancel"))
@router.message(F.text == "❌ Bekor qilish")
async def cancel_handler(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Jarayon bekor qilindi.", reply_markup=main_menu())


@router.message(F.text == "📝 Ro‘yxatdan o‘tish")
async def registration_start(message: Message, state: FSMContext) -> None:
    user = await get_user(message.from_user.id)
    if user:
        text = "⚠️ Siz avval ro‘yxatdan o‘tgansiz."
        if user.test_completed and user.attempt:
            await message.answer(
                "🎉 <b>Test muvaffaqiyatli tugadi!</b>",
                reply_markup=main_menu(),
            )
            return

        await message.answer(
            text + "\n\n🧠 Test qolgan joyidan davom etadi.",
            reply_markup=ReplyKeyboardRemove(),
        )
        await start_or_resume_test(message.from_user.id, message.answer)
        return

    await state.clear()
    await state.set_state(RegistrationStates.full_name)
    await message.answer(
        "👤 Ism va familiyangizni kiriting:\n\nMasalan: Sodiqjonov Abbos",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(RegistrationStates.full_name)
async def registration_full_name(message: Message, state: FSMContext) -> None:
    full_name = validate_full_name(message.text or "")
    if not full_name:
        await message.answer("❌ Ism-familiyani to‘liq va faqat harflar bilan kiriting.")
        return

    await state.update_data(full_name=full_name)
    await state.set_state(RegistrationStates.birth_date)
    await message.answer(
        "📅 Tug‘ilgan sanangizni kiriting.\n\n"
        "Format: KUN.OY.YIL\nMasalan: 25.08.2005"
    )


@router.message(RegistrationStates.birth_date)
async def registration_birth_date(message: Message, state: FSMContext) -> None:
    birth_date = parse_birth_date(message.text or "")
    if not birth_date:
        await message.answer("❌ Sana noto‘g‘ri. Masalan: 25.08.2005")
        return

    await state.update_data(birth_date=birth_date.isoformat())
    await state.set_state(RegistrationStates.primary_phone)
    await message.answer(
        "📱 Asosiy telefon raqamingizni yuboring yoki +998901234567 formatida yozing.",
        reply_markup=phone_keyboard(),
    )


def message_phone(message: Message) -> str | None:
    if message.contact:
        if message.contact.user_id and message.contact.user_id != message.from_user.id:
            return None
        return normalize_phone(message.contact.phone_number)
    return normalize_phone(message.text or "")


@router.message(RegistrationStates.primary_phone)
async def registration_primary_phone(message: Message, state: FSMContext) -> None:
    phone = message_phone(message)
    if not phone:
        await message.answer("❌ Telefon raqam noto‘g‘ri. +998901234567 formatida yuboring.")
        return

    async with SessionLocal() as session:
        exists = await session.scalar(select(User.id).where(User.primary_phone == phone))
    if exists:
        await message.answer("❌ Bu telefon raqam avval ro‘yxatdan o‘tgan.")
        return

    await state.update_data(primary_phone=phone)
    await state.set_state(RegistrationStates.additional_phone)
    await message.answer(
        "☎️ Qo‘shimcha telefon raqamingizni yuboring yoki +998901234567 formatida yozing.",
        reply_markup=additional_phone_keyboard(),
    )


@router.message(RegistrationStates.additional_phone)
async def registration_additional_phone(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    additional_phone = message_phone(message)
    if not additional_phone:
        await message.answer(
            "❌ Qo‘shimcha raqam noto‘g‘ri yoki boshqa kishining kontakti yuborildi."
        )
        return
    if additional_phone == data["primary_phone"]:
        await message.answer(
            "❌ Qo‘shimcha raqam asosiy raqam bilan bir xil bo‘lmasligi kerak."
        )
        return

    await state.update_data(additional_phone=additional_phone)
    data = await state.get_data()
    birth_date = datetime.fromisoformat(data["birth_date"]).strftime("%d.%m.%Y")
    await state.set_state(RegistrationStates.confirm)
    await message.answer(
        "📋 <b>Kiritilgan ma’lumotlar:</b>\n\n"
        f"👤 Ism-familiya: {html.escape(data['full_name'])}\n"
        f"📅 Tug‘ilgan sana: {birth_date}\n"
        f"📱 Asosiy telefon: {data['primary_phone']}\n"
        f"☎️ Qo‘shimcha telefon: {additional_phone}\n\n"
        "Ma’lumotlar to‘g‘rimi?",
        reply_markup=confirm_registration_keyboard(),
    )


@router.callback_query(RegistrationStates.confirm, F.data == "register:restart")
async def registration_restart(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    await state.set_state(RegistrationStates.full_name)
    await callback.message.answer(
        "👤 Ism va familiyangizni qayta kiriting:",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.callback_query(RegistrationStates.confirm, F.data == "register:cancel")
async def registration_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.clear()
    await callback.message.answer(
        "Ro‘yxatdan o‘tish bekor qilindi.",
        reply_markup=main_menu(),
    )


@router.callback_query(RegistrationStates.confirm, F.data == "register:confirm")
async def registration_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    data = await state.get_data()
    user = User(
        telegram_id=callback.from_user.id,
        username=callback.from_user.username,
        full_name=data["full_name"],
        birth_date=datetime.fromisoformat(data["birth_date"]).date(),
        primary_phone=data["primary_phone"],
        additional_phone=data.get("additional_phone"),
    )

    try:
        async with SessionLocal() as session:
            session.add(user)
            await session.commit()
    except IntegrityError:
        await state.clear()
        await callback.message.answer(
            "⚠️ Siz yoki bu telefon raqam avval ro‘yxatdan o‘tgan.",
            reply_markup=main_menu(),
        )
        return

    await state.clear()
    # Tasdiqlash bosilganda alohida muvaffaqiyat xabari yuborilmaydi.
    # Kiritilgan ma’lumotlar va tasdiqlash tugmalari turgan xabarning
    # o‘zi birinchi test savoliga almashtiriladi.
    await start_or_resume_test(
        callback.from_user.id,
        callback.message.answer,
        replace_message=callback.message,
    )


async def start_or_resume_test(
    telegram_id: int,
    send: Callable[..., Awaitable[Message]],
    replace_message: Message | None = None,
) -> None:
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(User.telegram_id == telegram_id))
        if not user:
            await send("⚠️ Avval ro‘yxatdan o‘ting.", reply_markup=main_menu())
            return

        attempt = await session.scalar(
            select(TestAttempt).where(TestAttempt.user_id == user.id)
        )
        questions = (
            await session.scalars(
                select(Question)
                .where(Question.is_active.is_(True))
                .order_by(Question.position)
            )
        ).all()

        if not questions:
            await send("⚠️ Test savollari topilmadi.")
            return

        if user.test_completed or (attempt and attempt.status == "completed"):
            await send(
                "🎉 <b>Test muvaffaqiyatli tugadi!</b>",
                reply_markup=main_menu(),
            )
            return

        if not attempt:
            attempt = TestAttempt(
                user_id=user.id,
                total_questions=len(questions),
                status="started",
            )
            session.add(attempt)
            await session.commit()
            await session.refresh(attempt)
        else:
            attempt.total_questions = len(questions)
            await session.commit()

        index = min(attempt.current_index, len(questions) - 1)
        question = questions[index]
        attempt_id = attempt.id
        total = len(questions)

    if replace_message is not None:
        try:
            await replace_message.edit_text(
                build_question_text(question, index + 1, total),
                reply_markup=answer_keyboard(attempt_id, question.id),
            )
            return
        except TelegramBadRequest:
            logger.exception("Tasdiqlash xabarini test savoliga almashtirib bo‘lmadi")

    await send_question(send, attempt_id, question, index + 1, total)


def build_question_text(question: Question, number: int, total: int) -> str:
    return (
        f"🧠 <b>{number}-savol / {total}</b>\n\n"
        f"{html.escape(question.text)}\n\n"
        f"A) {html.escape(question.option_a)}\n"
        f"B) {html.escape(question.option_b)}\n"
        f"C) {html.escape(question.option_c)}\n"
        f"D) {html.escape(question.option_d)}"
    )


async def send_question(
    send: Callable[..., Awaitable[Message]],
    attempt_id: int,
    question: Question,
    number: int,
    total: int,
) -> None:
    await send(
        build_question_text(question, number, total),
        reply_markup=answer_keyboard(attempt_id, question.id),
    )


@router.callback_query(F.data.startswith("answer:"))
async def answer_callback(callback: CallbackQuery) -> None:
    try:
        _, attempt_id_raw, question_id_raw, selected = callback.data.split(":")
        attempt_id = int(attempt_id_raw)
        question_id = int(question_id_raw)
    except (ValueError, AttributeError):
        await callback.answer("Noto‘g‘ri so‘rov.", show_alert=True)
        return

    if selected not in {"A", "B", "C", "D"}:
        await callback.answer("Noto‘g‘ri variant.", show_alert=True)
        return

    async with SessionLocal() as session:
        attempt = await session.get(TestAttempt, attempt_id)
        if not attempt:
            await callback.answer("Test urinish topilmadi.", show_alert=True)
            return

        user = await session.get(User, attempt.user_id)
        if not user or user.telegram_id != callback.from_user.id:
            await callback.answer("Bu test sizga tegishli emas.", show_alert=True)
            return

        if attempt.status == "completed" or user.test_completed:
            await callback.answer("Test allaqachon tugagan.", show_alert=True)
            return

        question = await session.get(Question, question_id)
        if not question:
            await callback.answer("Savol topilmadi.", show_alert=True)
            return

        expected_question = await session.scalar(
            select(Question)
            .where(Question.is_active.is_(True))
            .order_by(Question.position)
            .offset(attempt.current_index)
            .limit(1)
        )
        if not expected_question or expected_question.id != question_id:
            await callback.answer(
                "Bu savolga javob berilgan yoki navbati o‘tgan.",
                show_alert=True,
            )
            return

        is_correct = selected == question.correct_option
        session.add(
            UserAnswer(
                attempt_id=attempt.id,
                question_id=question.id,
                selected_option=selected,
                is_correct=is_correct,
            )
        )
        if is_correct:
            attempt.correct_answers += 1
        else:
            attempt.wrong_answers += 1
        attempt.current_index += 1

        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            await callback.answer(
                "Siz bu savolga avval javob bergansiz.",
                show_alert=True,
            )
            return

        total = (
            await session.scalar(
                select(func.count(Question.id)).where(Question.is_active.is_(True))
            )
            or 0
        )

        if attempt.current_index >= total:
            attempt.total_questions = total
            attempt.percentage = (
                round(attempt.correct_answers / total * 100, 2) if total else 0
            )
            attempt.status = "completed"
            attempt.finished_at = datetime.utcnow()
            user.test_completed = True
            await session.commit()

            answer_rows = (
                await session.execute(
                    select(UserAnswer, Question)
                    .join(Question, UserAnswer.question_id == Question.id)
                    .where(UserAnswer.attempt_id == attempt.id)
                    .order_by(Question.position)
                )
            ).all()
            completed_user = user
            completed_attempt = attempt
            completed_answer_rows = list(answer_rows)
            completed = True
            next_question = None
            next_number = 0
        else:
            next_question = await session.scalar(
                select(Question)
                .where(Question.is_active.is_(True))
                .order_by(Question.position)
                .offset(attempt.current_index)
                .limit(1)
            )
            next_number = attempt.current_index + 1
            await session.commit()
            completed = False

    # Foydalanuvchiga har bir javobdan keyin to‘g‘ri/noto‘g‘ri degan
    # xabar ko‘rsatilmaydi. Callback faqat jim yopiladi.
    await callback.answer()

    if completed:
        await notify_admins_about_result(
            callback.bot,
            user=completed_user,
            attempt=completed_attempt,
            answer_rows=completed_answer_rows,
        )
        try:
            await callback.message.edit_text(
                "🎉 <b>Test muvaffaqiyatli tugadi!</b>",
                reply_markup=None,
            )
        except TelegramBadRequest:
            await callback.message.answer(
                "🎉 <b>Test muvaffaqiyatli tugadi!</b>",
                reply_markup=ReplyKeyboardRemove(),
            )
        return

    if next_question:
        # Keyingi savol yangi xabar bo‘lib tushmaydi; aynan oldingi savol
        # xabari tahrirlanib, uning o‘rniga chiqadi.
        try:
            await callback.message.edit_text(
                build_question_text(next_question, next_number, total),
                reply_markup=answer_keyboard(attempt_id, next_question.id),
            )
        except TelegramBadRequest:
            await send_question(
                callback.message.answer,
                attempt_id,
                next_question,
                next_number,
                total,
            )
