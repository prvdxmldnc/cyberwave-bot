from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from bot.keyboards.main_menu import MAIN_MENU_TEXT, main_menu_keyboard
from cyberwave.config import settings
from cyberwave.db import SessionLocal
from cyberwave.services.links import profile_bot_link, profile_web_link
from cyberwave.services.users import get_or_create_user

router = Router()


@router.message(CommandStart(deep_link=False))
async def start_no_payload(message: Message) -> None:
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
