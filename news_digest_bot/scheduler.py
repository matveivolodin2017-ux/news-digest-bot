"""Digest delivery: shared collection logic plus the scheduled broadcast job."""

from __future__ import annotations

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from .collector import Article, collect
from .config import Settings
from .db import Database
from .dedup import canonical_url, filter_new, item_hash
from .summarize import summarize

logger = logging.getLogger(__name__)


async def collect_new(db: Database, settings: Settings, topic: str) -> list[Article]:
    """Collect a topic, drop already-seen items, and cap to MAX_ITEMS."""
    articles = await collect(topic)
    fresh = await filter_new(db, articles)
    return fresh[: settings.max_items]


async def _mark_seen(db: Database, articles: list[Article]) -> None:
    for article in articles:
        await db.mark_seen(item_hash(article), canonical_url(article.link))


async def _send(bot: Bot, chat_id: int, text: str) -> bool:
    try:
        await bot.send_message(chat_id, text)
        return True
    except TelegramForbiddenError:
        logger.info("Chat %s has blocked the bot; skipping", chat_id)
    except TelegramBadRequest as exc:
        logger.warning("Could not send digest to %s: %s", chat_id, exc)
    return False


async def send_user_digest(
    bot: Bot, db: Database, settings: Settings, chat_id: int, topics: list[str]
) -> bool:
    """Send an on-demand digest for one user's topics. Returns True if anything was sent."""
    sent_any = False
    for topic in topics:
        fresh = await collect_new(db, settings, topic)
        if not fresh:
            continue
        text = await summarize(topic, fresh, settings)
        if await _send(bot, chat_id, text):
            await _mark_seen(db, fresh)
            sent_any = True
    return sent_any


async def broadcast_digest(bot: Bot, db: Database, settings: Settings) -> None:
    """Scheduled job: for each subscribed topic, summarize once and fan out to subscribers."""
    for topic in await db.topics_with_subscribers():
        fresh = await collect_new(db, settings, topic)
        if not fresh:
            continue
        text = await summarize(topic, fresh, settings)
        subscribers = await db.get_subscribers(topic)
        delivered = False
        for chat_id in subscribers:
            if await _send(bot, chat_id, text):
                delivered = True
        # Mark seen only after a successful delivery so failures are retried next run.
        if delivered:
            await _mark_seen(db, fresh)
        logger.info(
            "Topic '%s': %d new item(s) for %d subscriber(s)",
            topic,
            len(fresh),
            len(subscribers),
        )


def setup_scheduler(bot: Bot, db: Database, settings: Settings) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        broadcast_digest,
        trigger=CronTrigger.from_crontab(settings.digest_cron, timezone="UTC"),
        args=(bot, db, settings),
        id="digest",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    return scheduler
