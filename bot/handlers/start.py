import logging

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import Message

from bot.keyboards.common import menu_inline_keyboard
from bot.keyboards.main_menu import MAIN_MENU_TEXT, main_menu_keyboard
from cyberwave.config import settings
from cyberwave.db import SessionLocal
from cyberwave.services.links import profile_bot_link, profile_web_link
from cyberwave.services.start_payload import parse_start_payload
from cyberwave.services.users import get_or_create_user

router = Router()
logger = logging.getLogger(__name__)


async def show_main_menu(message: Message) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(
            session=session,
            tg_id=message.from_user.id,
            username=message.from_user.username,
            full_name=message.from_user.full_name,
        )

    lines = [
        MAIN_MENU_TEXT,
        '',
        f"Профиль: {profile_bot_link(settings.bot_username, user.profile_token)}",
    ]
    web_link = profile_web_link(user.profile_token)
    if web_link:
        lines.append(f'Сайт: {web_link}')

    await message.answer('\n'.join(lines), reply_markup=main_menu_keyboard())


async def start_plain(message: Message) -> None:
    await show_main_menu(message)


@router.message(CommandStart())
async def start_entry(message: Message, command: CommandObject) -> None:
    payload = command.args
    parsed = parse_start_payload(payload)
    logger.info('start payload kind=%s present=%s', parsed.kind if parsed else 'none', bool(payload))

    if not parsed:
        await show_main_menu(message)
        return

    from bot.handlers.subscriptions import handle_start_category, handle_start_profile, handle_start_web

    if parsed.kind == 'u':
        await handle_start_profile(message, parsed.token)
        return
    if parsed.kind == 'c':
        await handle_start_category(message, parsed.token)
        return
    if parsed.kind == 'web':
        await handle_start_web(message, parsed.token)
        return

    await message.answer('Неизвестная ссылка.', reply_markup=menu_inline_keyboard())
