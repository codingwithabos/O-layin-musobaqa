from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📝 Ro‘yxatdan o‘tish")],
            [KeyboardButton(text="🔐 Admin")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Kerakli bo‘limni tanlang",
    )


def phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📲 Telefon raqamni yuborish", request_contact=True)],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def additional_phone_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📲 Qo‘shimcha raqamni yuborish", request_contact=True)],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def confirm_registration_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Tasdiqlash", callback_data="register:confirm")],
            [InlineKeyboardButton(text="✏️ Qayta kiritish", callback_data="register:restart")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="register:cancel")],
        ]
    )


def answer_keyboard(attempt_id: int, question_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="A", callback_data=f"answer:{attempt_id}:{question_id}:A"),
                InlineKeyboardButton(text="B", callback_data=f"answer:{attempt_id}:{question_id}:B"),
            ],
            [
                InlineKeyboardButton(text="C", callback_data=f"answer:{attempt_id}:{question_id}:C"),
                InlineKeyboardButton(text="D", callback_data=f"answer:{attempt_id}:{question_id}:D"),
            ],
        ]
    )


def admin_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👥 Foydalanuvchilar"), KeyboardButton(text="📊 Natijalar")],
            [KeyboardButton(text="📤 Excel hisobot")],
            [KeyboardButton(text="🚪 Chiqish")],
        ],
        resize_keyboard=True,
        input_field_placeholder="Admin bo‘limini tanlang",
    )


def admin_results_keyboard(attempts: list[tuple[int, str]]) -> InlineKeyboardMarkup:
    """Create buttons for opening each user's full answer sheet."""
    rows = [
        [
            InlineKeyboardButton(
                text=f"📝 {index}. {full_name[:35]}",
                callback_data=f"admin_result:{attempt_id}",
            )
        ]
        for index, (attempt_id, full_name) in enumerate(attempts, start=1)
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)
