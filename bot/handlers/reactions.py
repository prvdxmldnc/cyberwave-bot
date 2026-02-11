from aiogram import F, Router
from aiogram.types import CallbackQuery
from sqlalchemy import select

from cyberwave.db import SessionLocal
from cyberwave.models import Reaction
from cyberwave.services.reactions import normalize_reaction
from cyberwave.services.users import get_or_create_user

router = Router()


@router.callback_query(F.data.startswith('react:'))
async def react_to_post(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    _, post_id_raw, emoji = callback.data.split(':', 2)
    post_id = int(post_id_raw)
    try:
        emoji = normalize_reaction(emoji)
    except ValueError:
        await callback.answer('Недопустимая реакция', show_alert=True)
        return

    async with SessionLocal() as session:
        user = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        existing = await session.scalar(
            select(Reaction).where(Reaction.post_id == post_id, Reaction.user_id == user.id)
        )
        if existing:
            existing.emoji = emoji
        else:
            session.add(Reaction(post_id=post_id, user_id=user.id, emoji=emoji))
        await session.commit()

    await callback.answer(f'Реакция: {emoji}')
