"""Deduplication: canonical URLs, title hashing, and filtering already-seen items."""

from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

if TYPE_CHECKING:
    from .collector import Article
    from .db import Database

_WHITESPACE = re.compile(r"\s+")
_TRACKING_PARAMS = {
    "fbclid",
    "gclid",
    "yclid",
    "mc_cid",
    "mc_eid",
    "igshid",
    "ref",
    "ref_src",
    "spm",
}


def canonical_url(url: str) -> str:
    """Strip tracking query params and fragments so the same link maps to one URL."""
    parts = urlsplit(url)
    kept = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in _TRACKING_PARAMS and not key.lower().startswith("utm_")
    ]
    path = parts.path.rstrip("/") or "/"
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), path, urlencode(kept), "")
    )


def normalize_title(title: str) -> str:
    return _WHITESPACE.sub(" ", title.strip().lower())


def item_hash(article: Article) -> str:
    return hashlib.sha1(normalize_title(article.title).encode("utf-8")).hexdigest()


async def filter_new(db: Database, articles: list[Article]) -> list[Article]:
    """Return articles neither stored as seen nor duplicated within this batch."""
    new_items: list[Article] = []
    batch_hashes: set[str] = set()
    for article in articles:
        digest = item_hash(article)
        if digest in batch_hashes or await db.is_seen(digest):
            continue
        batch_hashes.add(digest)
        new_items.append(article)
    return new_items
