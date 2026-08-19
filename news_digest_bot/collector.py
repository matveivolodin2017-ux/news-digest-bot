"""Fetch and parse RSS feeds for a topic into normalized Article objects."""

from __future__ import annotations

import asyncio
import calendar
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit

import feedparser
import httpx

from .feeds import get_feeds

logger = logging.getLogger(__name__)

# A browser-like UA avoids 403s from feeds that reject default client agents.
_USER_AGENT = (
    "Mozilla/5.0 (compatible; NewsDigestBot/1.0; +https://github.com/example/news-digest-bot)"
)
_EPOCH_UTC = datetime(1970, 1, 1, tzinfo=timezone.utc)


@dataclass(slots=True)
class Article:
    title: str
    link: str
    summary: str
    published: datetime | None
    source: str


def _entry_datetime(entry: feedparser.FeedParserDict) -> datetime | None:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if not parsed:
        return None
    # feedparser returns time.struct_time in UTC; timegm avoids local-time skew.
    return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)


def _parse(content: bytes, fallback_source: str) -> list[Article]:
    parsed = feedparser.parse(content)
    source = parsed.feed.get("title") or fallback_source
    articles: list[Article] = []
    for entry in parsed.entries:
        title = (entry.get("title") or "").strip()
        link = (entry.get("link") or "").strip()
        if not title or not link:
            continue
        articles.append(
            Article(
                title=title,
                link=link,
                summary=entry.get("summary", "") or "",
                published=_entry_datetime(entry),
                source=source,
            )
        )
    return articles


async def _fetch(client: httpx.AsyncClient, url: str) -> bytes | None:
    try:
        response = await client.get(url, follow_redirects=True)
        response.raise_for_status()
        return response.content
    except httpx.HTTPError as exc:
        logger.warning("Failed to fetch feed %s: %s", url, exc)
        return None


async def collect(topic: str, *, timeout: float = 10.0) -> list[Article]:
    """Fetch all feeds of a topic concurrently and return articles, newest first."""
    urls = get_feeds(topic)
    if not urls:
        return []

    async with httpx.AsyncClient(
        timeout=timeout, headers={"User-Agent": _USER_AGENT}
    ) as client:
        contents = await asyncio.gather(*(_fetch(client, url) for url in urls))

    articles: list[Article] = []
    for url, content in zip(urls, contents):
        if content is None:
            continue
        try:
            # feedparser is CPU-bound; keep it off the event loop.
            parsed = await asyncio.to_thread(_parse, content, urlsplit(url).netloc)
        except Exception:  # a single malformed feed must not break the topic
            logger.warning("Failed to parse feed %s", url, exc_info=True)
            continue
        articles.extend(parsed)

    articles.sort(key=lambda a: a.published or _EPOCH_UTC, reverse=True)
    return articles
