"""Build a digest message for a topic, optionally via an LLM.

The LLM path is fully optional: when disabled or unavailable it falls back to a
heuristic summary, so the bot never fails just because a key is missing.
"""

from __future__ import annotations

import html
import logging
import re

from .collector import Article
from .config import Settings

logger = logging.getLogger(__name__)

_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE = re.compile(r"\s+")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?…])\s+")


def _clean_text(text: str) -> str:
    return _WHITESPACE.sub(" ", html.unescape(_TAG_RE.sub(" ", text))).strip()


def _first_sentences(text: str, count: int = 2, limit: int = 280) -> str:
    cleaned = _clean_text(text)
    if not cleaned:
        return ""
    snippet = " ".join(_SENTENCE_SPLIT.split(cleaned)[:count]).strip()
    if len(snippet) > limit:
        snippet = snippet[:limit].rsplit(" ", 1)[0] + "…"
    return snippet


def _link(article: Article) -> str:
    return (
        f'<a href="{html.escape(article.link, quote=True)}">'
        f"{html.escape(article.title)}</a>"
    )


def heuristic_digest(topic: str, articles: list[Article]) -> str:
    lines = [f"<b>📰 Дайджест: {html.escape(topic)}</b>", ""]
    for index, article in enumerate(articles, start=1):
        lines.append(f"{index}. {_link(article)}")
        snippet = _first_sentences(article.summary)
        source = html.escape(article.source)
        lines.append(f"<i>{source}</i> — {html.escape(snippet)}" if snippet else f"<i>{source}</i>")
        lines.append("")
    return "\n".join(lines).strip()


def _sources_block(articles: list[Article]) -> str:
    lines = ["", "<b>Источники:</b>"]
    lines += [f"{i}. {_link(a)}" for i, a in enumerate(articles, start=1)]
    return "\n".join(lines)


async def _llm_digest(topic: str, articles: list[Article], settings: Settings) -> str:
    from openai import AsyncOpenAI  # imported lazily: optional dependency path

    client = AsyncOpenAI(
        api_key=settings.openai_api_key, base_url=settings.openai_base_url
    )
    news = "\n".join(
        f"- {a.title}: {_first_sentences(a.summary, count=3, limit=400)}"
        for a in articles
    )
    prompt = (
        "Ты редактор новостного дайджеста. На основе списка новостей ниже составь "
        "краткую сводку на русском языке: 3-5 предложений, только факты, без "
        f"вступлений и оценок.\n\nТема: {topic}\n\nНовости:\n{news}"
    )
    response = await client.chat.completions.create(
        model=settings.openai_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
        max_tokens=400,
    )
    summary = (response.choices[0].message.content or "").strip()
    if not summary:
        raise ValueError("empty LLM response")
    return summary


async def summarize(topic: str, articles: list[Article], settings: Settings) -> str:
    """Return an HTML-formatted digest for the topic, or '' if there are no articles."""
    if not articles:
        return ""
    if settings.llm_enabled:
        try:
            summary = await _llm_digest(topic, articles, settings)
            header = f"<b>📰 Дайджест: {html.escape(topic)}</b>\n\n"
            return header + html.escape(summary) + "\n" + _sources_block(articles)
        except Exception as exc:  # any LLM/network error -> keep the digest working
            logger.warning("LLM summary failed, falling back to heuristic: %s", exc)
    return heuristic_digest(topic, articles)
