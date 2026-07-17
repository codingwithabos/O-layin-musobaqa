from sqlalchemy import func, select

from app.database.models import Question
from app.database.questions import QUESTIONS
from app.database.session import SessionLocal


async def seed_questions() -> None:
    async with SessionLocal() as session:
        count = await session.scalar(select(func.count(Question.id)))
        if count and count >= len(QUESTIONS):
            return

        existing_positions = set((await session.scalars(select(Question.position))).all())
        for position, text, a, b, c, d, correct in QUESTIONS:
            if position in existing_positions:
                continue
            session.add(
                Question(
                    position=position,
                    text=text,
                    option_a=a,
                    option_b=b,
                    option_c=c,
                    option_d=d,
                    correct_option=correct,
                )
            )
        await session.commit()
