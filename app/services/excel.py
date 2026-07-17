from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import BASE_DIR
from app.database.models import User
from app.database.session import SessionLocal


async def build_results_excel() -> Path:
    async with SessionLocal() as session:
        users = (
            await session.scalars(
                select(User).options(selectinload(User.attempt)).order_by(User.created_at.asc())
            )
        ).all()

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Natijalar"
    headers = [
        "№", "Telegram ID", "Username", "Ism-familiya", "Tug‘ilgan sana",
        "Asosiy telefon", "Qo‘shimcha telefon", "To‘g‘ri", "Noto‘g‘ri",
        "Jami", "Foiz", "Holat", "Boshlangan vaqt", "Tugagan vaqt",
        "Ro‘yxatdan o‘tgan vaqt",
    ]
    sheet.append(headers)
    for cell in sheet[1]:
        cell.font = Font(bold=True)

    for index, user in enumerate(users, start=1):
        attempt = user.attempt
        sheet.append([
            index,
            user.telegram_id,
            user.username or "",
            user.full_name,
            user.birth_date.strftime("%d.%m.%Y"),
            user.primary_phone,
            user.additional_phone or "",
            attempt.correct_answers if attempt else 0,
            attempt.wrong_answers if attempt else 0,
            attempt.total_questions if attempt else 0,
            (attempt.percentage / 100) if attempt else 0,
            attempt.status if attempt else "ishlanmagan",
            attempt.started_at.strftime("%d.%m.%Y %H:%M") if attempt else "",
            attempt.finished_at.strftime("%d.%m.%Y %H:%M") if attempt and attempt.finished_at else "",
            user.created_at.strftime("%d.%m.%Y %H:%M"),
        ])

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    for row in range(2, sheet.max_row + 1):
        sheet.cell(row=row, column=11).number_format = "0.00%"

    for column_cells in sheet.columns:
        max_length = max(len(str(cell.value or "")) for cell in column_cells)
        sheet.column_dimensions[get_column_letter(column_cells[0].column)].width = min(max_length + 2, 35)

    output = BASE_DIR / "exports" / f"test_natijalari_{datetime.now():%Y%m%d_%H%M%S}.xlsx"
    workbook.save(output)
    return output
