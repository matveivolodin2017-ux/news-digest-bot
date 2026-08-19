"""Entry point: wire up storage, bot, scheduler, and start polling."""

from __future__ import annotations

import asyncio
import logging

from .bot import create_bot, create_dispatcher, set_bot_commands
from .config import load_settings
from .db import Database
from .scheduler import setup_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("news_digest_bot")


async def main() -> None:
    settings = load_settings()

    db = Database(settings.db_path)
    await db.connect()

    bot = create_bot(settings)
    dp = create_dispatcher(db, settings)
    scheduler = setup_scheduler(bot, db, settings)

    await set_bot_commands(bot)
    scheduler.start()
    logger.info("Digest scheduled with cron '%s' (UTC)", settings.digest_cron)
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        await db.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
