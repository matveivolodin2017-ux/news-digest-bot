"""Registry mapping topics to their public RSS feed URLs."""

from __future__ import annotations

FEEDS: dict[str, list[str]] = {
    "tech": [
        "https://habr.com/ru/rss/all/all/?fl=ru",
        "https://feeds.arstechnica.com/arstechnica/index",
        "https://www.theverge.com/rss/index.xml",
    ],
    "world": [
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "https://www.aljazeera.com/xml/rss/all.xml",
    ],
    "science": [
        "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml",
        "https://www.sciencedaily.com/rss/all.xml",
        "https://phys.org/rss-feed/",
    ],
}


def list_topics() -> list[str]:
    return sorted(FEEDS)


def is_valid_topic(topic: str) -> bool:
    return topic in FEEDS


def get_feeds(topic: str) -> list[str]:
    return list(FEEDS.get(topic, []))
