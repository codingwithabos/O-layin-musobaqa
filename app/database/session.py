import asyncio
import logging

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.database.models import Base

logger = logging.getLogger(__name__)

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
    pool_recycle=300,
    pool_size=5,
    max_overflow=5,
)
SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db(max_attempts: int = 10, delay_seconds: int = 3) -> None:
    """PostgreSQL ishga tushishini kutadi va kerakli jadvallarni yaratadi."""
    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        try:
            async with engine.begin() as connection:
                await connection.execute(text("SELECT 1"))
                await connection.run_sync(Base.metadata.create_all)
            logger.info("PostgreSQL bazasiga ulanish muvaffaqiyatli.")
            return
        except Exception as error:
            last_error = error
            if attempt == max_attempts:
                break
            logger.warning(
                "PostgreSQL hali tayyor emas (%s/%s). %s soniyadan keyin qayta uriniladi.",
                attempt,
                max_attempts,
                delay_seconds,
            )
            await asyncio.sleep(delay_seconds)

    raise RuntimeError("PostgreSQL bazasiga ulanib bo'lmadi.") from last_error
