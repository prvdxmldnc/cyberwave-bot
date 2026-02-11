import secrets
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberwave.models import WebNonce


async def create_web_nonce(session: AsyncSession, user_id: int | None = None) -> WebNonce:
    nonce = WebNonce(nonce=secrets.token_urlsafe(18), user_id=user_id or 0)
    session.add(nonce)
    await session.commit()
    await session.refresh(nonce)
    return nonce


async def attach_nonce_to_user(session: AsyncSession, nonce: str, user_id: int) -> WebNonce | None:
    row = await session.scalar(select(WebNonce).where(WebNonce.nonce == nonce))
    if not row:
        row = WebNonce(nonce=nonce, user_id=user_id)
        session.add(row)
    else:
        row.user_id = user_id
    await session.commit()
    return row


async def consume_nonce(session: AsyncSession, nonce: str) -> WebNonce | None:
    row = await session.scalar(select(WebNonce).where(WebNonce.nonce == nonce, WebNonce.used_at.is_(None)))
    if not row:
        return None
    row.used_at = datetime.utcnow()
    await session.commit()
    return row
