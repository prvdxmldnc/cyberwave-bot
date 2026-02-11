import logging

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.filters.command import CommandObject
from aiogram.types import Message

from bot.keyboards.common import menu_inline_keyboard
from bot.keyboards.main_menu import main_menu_keyboard
from cyberwave.config import settings
from cyberwave.db import SessionLocal
from cyberwave.services.links import profile_bot_link
from cyberwave.services.start_payload import parse_start_payload
from cyberwave.services.users import get_or_create_user

router = Router()
logger = logging.getLogger(__name__)

WELCOME_TEXT = (
    'Cyberwave — лента по категориям. Пиши посты и раскладывай по темам. '
    'Подписчики получают выбранные категории. 🔒 Приватные категории можно запросить — '
    'автор решит, что открыть. Офтоп приходит всем подписчикам автоматически.'
)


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

    lines = [WELCOME_TEXT, '', f"Профиль: {profile_bot_link(settings.bot_username, user.profile_token)}"]
    await message.answer('\n'.join(lines), reply_markup=main_menu_keyboard())


@router.message(CommandStart())
async def start_entry(message: Message, command: CommandObject) -> None:
    parsed = parse_start_payload(command.args)
    logger.info('start payload kind=%s', parsed.kind if parsed else 'none')

    if not parsed:
        await show_main_menu(message)
        return

    from bot.handlers.subscriptions import handle_start_category, handle_start_profile

    if parsed.kind == 'u':
        await handle_start_profile(message, parsed.token)
    elif parsed.kind == 'c':
        await handle_start_category(message, parsed.token)
    else:
        await message.answer('Неизвестная ссылка.', reply_markup=menu_inline_keyboard())
