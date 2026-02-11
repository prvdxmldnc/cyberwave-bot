import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberwave.models import User


async def get_or_create_user(
    session: AsyncSession,
    tg_id: int,
    username: str | None,
    full_name: str,
) -> User:
    user = await session.scalar(select(User).where(User.tg_id == tg_id))
    if user:
        user.username = username
        user.full_name = full_name
        await session.commit()
        return user

    user = User(
        tg_id=tg_id,
        username=username,
        full_name=full_name,
        profile_token=secrets.token_urlsafe(12),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user
