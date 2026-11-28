import asyncio
import logging
import os
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from config import BOT_TOKEN
import db
from handlers import admin, user

logging.basicConfig(level=logging.INFO)


async def health_check(request: web.Request) -> web.Response:
    return web.Response(text="OK", status=200)


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    app.router.add_get("/health", health_check)

    port = int(os.getenv("PORT", 8080))
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=port)
    await site.start()
    logging.info("Health-check server 0.0.0.0:%d da ishga tushdi.", port)


async def main():
    # Initialize database tables if init_db is defined
    if hasattr(db, "init_db"):
        await db.init_db()

    # Start health-check web server for Render
    await start_web_server()

    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    # Include routers (admin first to catch admin commands reliably)
    dp.include_router(admin.router)
    dp.include_router(user.router)

    # Start polling with explicit chat_join_request update support
    await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logging.info("Bot to'xtatildi.")
