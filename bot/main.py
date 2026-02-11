import asyncio
import contextlib
import logging

from aiogram import Bot, Dispatcher

from bot.handlers.categories import router as categories_router
from bot.handlers.menu import router as menu_router
from bot.handlers.posting import router as posting_router
from bot.handlers.posts import router as posts_router
from bot.handlers.reactions import router as reactions_router
from bot.handlers.replies import router as replies_router
from bot.handlers.start import router as start_router
from bot.handlers.subscribers import router as subscribers_router
from bot.handlers.subscriptions import router as subscriptions_router
from cyberwave.config import settings
from cyberwave.db import SessionLocal
from cyberwave.services.deliveries import run_delivery_worker


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    bot = Bot(token=settings.bot_token)
    dp = Dispatcher()
    dp.include_router(menu_router)
    dp.include_router(start_router)
    dp.include_router(categories_router)
    dp.include_router(subscriptions_router)
    dp.include_router(subscribers_router)
    dp.include_router(posting_router)
    dp.include_router(posts_router)
    dp.include_router(reactions_router)
    dp.include_router(replies_router)

    worker_task = asyncio.create_task(run_delivery_worker(bot, SessionLocal))
    try:
        await dp.start_polling(bot)
    finally:
        worker_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await worker_task


if __name__ == '__main__':
    asyncio.run(main())
