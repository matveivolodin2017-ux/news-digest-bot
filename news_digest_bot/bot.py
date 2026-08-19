"""aiogram v3 command handlers and bot/dispatcher factories."""

from __future__ import annotations

import logging

from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import BotCommand, Message

from .config import Settings
from .db import Database
from .feeds import is_valid_topic, list_topics
from .scheduler import send_user_digest

logger = logging.getLogger(__name__)
router = Router()

HELP_TEXT = (
    "Я собираю новости по темам и присылаю дайджест по расписанию.\n\n"
    "Команды:\n"
    "/topics — доступные темы\n"
    "/subscribe <тема> — подписаться\n"
    "/unsubscribe <тема> — отписаться\n"
    "/mysubs — мои подписки\n"
    "/digest — прислать дайджест по моим темам сейчас\n"
    "/help — эта справка"
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("topics"))
async def cmd_topics(message: Message) -> None:
    topics = ", ".join(list_topics())
    await message.answer(
        f"Доступные темы: {topics}\n\nПодписка: /subscribe <тема>"
    )


@router.message(Command("subscribe"))
async def cmd_subscribe(message: Message, command: CommandObject, db: Database) -> None:
    topic = (command.args or "").strip().lower()
    if not topic:
        await message.answer("Укажите тему, например: /subscribe tech")
        return
    if not is_valid_topic(topic):
        await message.answer(f"Неизвестная тема «{topic}». Список тем: /topics")
        return
    created = await db.subscribe(message.chat.id, topic)
    await message.answer(
        f"Вы подписались на «{topic}»." if created else f"Вы уже подписаны на «{topic}»."
    )


@router.message(Command("unsubscribe"))
async def cmd_unsubscribe(message: Message, command: CommandObject, db: Database) -> None:
    topic = (command.args or "").strip().lower()
    if not topic:
        await message.answer("Укажите тему, например: /unsubscribe tech")
        return
    removed = await db.unsubscribe(message.chat.id, topic)
    await message.answer(
        f"Подписка на «{topic}» отменена."
        if removed
        else f"Вы не были подписаны на «{topic}»."
    )


@router.message(Command("mysubs"))
async def cmd_mysubs(message: Message, db: Database) -> None:
    topics = await db.list_topics_for_chat(message.chat.id)
    if topics:
        await message.answer("Ваши подписки: " + ", ".join(topics))
    else:
        await message.answer("У вас пока нет подписок. Список тем: /topics")


@router.message(Command("digest"))
async def cmd_digest(
    message: Message, bot: Bot, db: Database, settings: Settings
) -> None:
    topics = await db.list_topics_for_chat(message.chat.id)
    if not topics:
        await message.answer("Сначала подпишитесь на темы: /topics")
        return
    await message.answer("Собираю свежие новости…")
    sent = await send_user_digest(bot, db, settings, message.chat.id, topics)
    if not sent:
        await message.answer("Свежих новостей по вашим темам пока нет.")


def create_bot(settings: Settings) -> Bot:
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(
            parse_mode=ParseMode.HTML, link_preview_is_disabled=True
        ),
    )


def create_dispatcher(db: Database, settings: Settings) -> Dispatcher:
    dp = Dispatcher()
    # Values placed on the dispatcher are injected into handlers by name.
    dp["db"] = db
    dp["settings"] = settings
    dp.include_router(router)
    return dp


async def set_bot_commands(bot: Bot) -> None:
    await bot.set_my_commands(
        [
            BotCommand(command="start", description="О боте"),
            BotCommand(command="help", description="Помощь"),
            BotCommand(command="topics", description="Доступные темы"),
            BotCommand(command="subscribe", description="Подписаться на тему"),
            BotCommand(command="unsubscribe", description="Отписаться от темы"),
            BotCommand(command="mysubs", description="Мои подписки"),
            BotCommand(command="digest", description="Дайджест сейчас"),
        ]
    )
