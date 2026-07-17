from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message, ReplyKeyboardRemove
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database.models import AdminRecipient, Question, TestAttempt, User, UserAnswer
from app.database.session import SessionLocal
from app.keyboards import admin_menu, admin_results_keyboard, main_menu
from app.services.excel import build_results_excel
from app.states import AdminLoginStates

router = Router(name="admin")
AUTHENTICATED_ADMINS: set[int] = set()


def is_admin(user_id: int) -> bool:
    return user_id in AUTHENTICATED_ADMINS


@router.message(F.text == "🔐 Admin")
async def admin_login_start(message: Message, state: FSMContext) -> None:
    if is_admin(message.from_user.id):
        await message.answer("✅ Admin panel ochildi.", reply_markup=admin_menu())
        return

    await state.clear()
    await state.set_state(AdminLoginStates.login)
    await message.answer(
        "🔐 Admin loginini kiriting:",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(AdminLoginStates.login)
async def admin_login(message: Message, state: FSMContext) -> None:
    await state.update_data(admin_login=(message.text or "").strip())
    await state.set_state(AdminLoginStates.password)
    await message.answer("🔑 Admin parolini kiriting:")


@router.message(AdminLoginStates.password)
async def admin_password(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    login_ok = data.get("admin_login") == settings.admin_login
    password_ok = (message.text or "") == settings.admin_password

    try:
        await message.delete()
    except Exception:
        pass

    await state.clear()
    if not (login_ok and password_ok):
        await message.answer(
            "❌ Login yoki parol noto‘g‘ri.",
            reply_markup=main_menu(),
        )
        return

    AUTHENTICATED_ADMINS.add(message.from_user.id)
    async with SessionLocal() as session:
        existing_admin = await session.scalar(
            select(AdminRecipient).where(
                AdminRecipient.telegram_id == message.from_user.id
            )
        )
        if not existing_admin:
            session.add(AdminRecipient(telegram_id=message.from_user.id))
            await session.commit()

    await message.answer(
        "✅ Admin panelga muvaffaqiyatli kirdingiz.\n\n"
        "🔔 Siz adminlar ro‘yxatiga saqlandingiz. Endi yangi test "
        "natijalari va barcha javoblar sizga ham, boshqa kirgan "
        "adminlarga ham avtomatik yuboriladi.",
        reply_markup=admin_menu(),
    )


@router.message(F.text == "🚪 Chiqish")
async def admin_logout(message: Message, state: FSMContext) -> None:
    AUTHENTICATED_ADMINS.discard(message.from_user.id)
    await state.clear()
    await message.answer("Admin paneldan chiqdingiz.", reply_markup=main_menu())


@router.message(F.text == "👥 Foydalanuvchilar")
async def admin_users(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(
            "❌ Avval admin sifatida kiring.",
            reply_markup=main_menu(),
        )
        return

    async with SessionLocal() as session:
        users = (
            await session.scalars(
                select(User)
                .options(selectinload(User.attempt))
                .order_by(User.created_at.desc())
                .limit(30)
            )
        ).all()

    if not users:
        await message.answer("Foydalanuvchilar yo‘q.")
        return

    lines = ["👥 <b>Foydalanuvchilar ma’lumotlari</b>", ""]
    for index, user in enumerate(users, start=1):
        status_text = (
            "✅ Test tugallangan"
            if user.test_completed
            else "⏳ Test davom etmoqda"
        )
        username = f"@{html.escape(user.username)}" if user.username else "—"
        created_at = user.created_at.strftime("%d.%m.%Y %H:%M")
        birth_date = user.birth_date.strftime("%d.%m.%Y")
        lines.extend(
            [
                f"<b>{index}. {html.escape(user.full_name)}</b>",
                f"🆔 Telegram ID: <code>{user.telegram_id}</code>",
                f"🔗 Username: {username}",
                f"📅 Tug‘ilgan sana: {birth_date}",
                f"📱 Asosiy telefon: <code>{html.escape(user.primary_phone)}</code>",
                f"☎️ Qo‘shimcha telefon: "
                f"<code>{html.escape(user.additional_phone or '—')}</code>",
                f"📝 Holati: {status_text}",
                f"🕐 Ro‘yxatdan o‘tgan: {created_at}",
                "",
            ]
        )

    full_text = "\n".join(lines).strip()
    for chunk in split_telegram_text(full_text):
        await message.answer(chunk)


def option_text(question: Question, option: str) -> str:
    values = {
        "A": question.option_a,
        "B": question.option_b,
        "C": question.option_c,
        "D": question.option_d,
    }
    return values.get(option, "Noma’lum javob")


def split_telegram_text(text: str, limit: int = 3800) -> list[str]:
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


@router.message(F.text == "📊 Natijalar")
async def admin_results(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(
            "❌ Avval admin sifatida kiring.",
            reply_markup=main_menu(),
        )
        return

    async with SessionLocal() as session:
        attempts = (
            await session.scalars(
                select(TestAttempt)
                .where(TestAttempt.status == "completed")
                .options(selectinload(TestAttempt.user))
                .order_by(TestAttempt.finished_at.desc())
                .limit(20)
            )
        ).all()

    if not attempts:
        await message.answer("Hozircha tugallangan test natijalari yo‘q.")
        return

    lines = [
        "🏆 <b>Oxirgi test natijalari</b>",
        "",
        "To‘liq javoblarni ko‘rish uchun o‘quvchini tanlang:",
        "",
    ]
    for index, attempt in enumerate(attempts, start=1):
        lines.append(
            f"{index}. {html.escape(attempt.user.full_name)} — "
            f"{attempt.correct_answers}/{attempt.total_questions} "
            f"({attempt.percentage:.1f}%)"
        )

    keyboard_data = [(attempt.id, attempt.user.full_name) for attempt in attempts]
    await message.answer(
        "\n".join(lines),
        reply_markup=admin_results_keyboard(keyboard_data),
    )


@router.callback_query(F.data.startswith("admin_result:"))
async def admin_result_details(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("Avval admin sifatida kiring.", show_alert=True)
        return

    try:
        attempt_id = int(callback.data.split(":", maxsplit=1)[1])
    except (ValueError, AttributeError, IndexError):
        await callback.answer("Noto‘g‘ri so‘rov.", show_alert=True)
        return

    async with SessionLocal() as session:
        attempt = await session.scalar(
            select(TestAttempt)
            .where(
                TestAttempt.id == attempt_id,
                TestAttempt.status == "completed",
            )
            .options(selectinload(TestAttempt.user))
        )
        if not attempt:
            await callback.answer("Natija topilmadi.", show_alert=True)
            return

        answer_rows = (
            await session.execute(
                select(UserAnswer, Question)
                .join(Question, UserAnswer.question_id == Question.id)
                .where(UserAnswer.attempt_id == attempt.id)
                .order_by(Question.position)
            )
        ).all()
        user = attempt.user

    lines = [
        "📝 <b>Foydalanuvchining test javoblari</b>",
        f"👤 {html.escape(user.full_name)}",
        "",
    ]
    for index, (answer, question) in enumerate(answer_rows, start=1):
        mark = "✅" if answer.is_correct else "❌"
        lines.extend(
            [
                f"<b>{index}. {html.escape(question.text)}</b>",
                f"{mark} Tanlangan: {answer.selected_option}) "
                f"{html.escape(option_text(question, answer.selected_option))}",
                f"🔑 To‘g‘ri javob: {question.correct_option}) "
                f"{html.escape(option_text(question, question.correct_option))}",
                "",
            ]
        )

    await callback.answer()
    full_text = "\n".join(lines).strip()
    for chunk in split_telegram_text(full_text):
        await callback.message.answer(chunk)


@router.message(F.text == "📤 Excel hisobot")
async def admin_excel(message: Message) -> None:
    if not is_admin(message.from_user.id):
        await message.answer(
            "❌ Avval admin sifatida kiring.",
            reply_markup=main_menu(),
        )
        return

    path = await build_results_excel()
    await message.answer_document(
        FSInputFile(path),
        caption="📊 Test natijalari Excel hisoboti",
    )
