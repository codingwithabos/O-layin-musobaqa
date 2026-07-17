import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import settings
from app.database.seed import seed_questions
from app.database.session import engine, init_db
from app.handlers.admin import router as admin_router
from app.handlers.user import router as user_router


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    await init_db()
    await seed_questions()

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dispatcher = Dispatcher()

    # User router is intentionally registered first. Its /start and /cancel
    # handlers must work from every FSM state, including admin login/reset.
    # Otherwise a state handler may treat /start as a login, password or
    # Telegram ID value and keep the user stuck in that step.
    dispatcher.include_router(user_router)
    dispatcher.include_router(admin_router)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
