import asyncio
import logging
from datetime import datetime

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from cyberwave.models import (
    Category,
    Delivery,
    DeliveryStatus,
    Post,
    Subscription,
    SubscriptionCategory,
    SubscriptionStatus,
    User,
)
from cyberwave.services.rules import filter_category_recipients

logger = logging.getLogger(__name__)


async def create_post_and_deliveries(
    session: AsyncSession,
    owner_id: int,
    text: str,
    category_id: int | None,
    is_offtopic: bool,
) -> Post:
    post = Post(owner_id=owner_id, text=text, category_id=category_id, is_offtopic=is_offtopic)
    session.add(post)
    await session.flush()

    recipients = await _resolve_recipients(session, owner_id, category_id, is_offtopic)
    session.add_all([Delivery(post_id=post.id, recipient_id=r) for r in recipients])
    await session.commit()
    await session.refresh(post)
    return post


async def _resolve_recipients(
    session: AsyncSession,
    owner_id: int,
    category_id: int | None,
    is_offtopic: bool,
) -> list[int]:
    if is_offtopic:
        rows = await session.scalars(
            select(Subscription.subscriber_id).where(
                Subscription.publisher_id == owner_id,
                Subscription.status == SubscriptionStatus.active,
            )
        )
        return list(rows)

    if not category_id:
        return []

    category = await session.get(Category, category_id)
    if not category or category.access_level.value == 'private':
        return []

    rows = await session.execute(
        select(Subscription.subscriber_id, SubscriptionCategory.enabled)
        .join(SubscriptionCategory, SubscriptionCategory.subscription_id == Subscription.id)
        .where(
            Subscription.publisher_id == owner_id,
            Subscription.status == SubscriptionStatus.active,
            SubscriptionCategory.category_id == category_id,
        )
    )
    return filter_category_recipients(list(rows.all()))


async def fetch_pending_deliveries(session: AsyncSession, limit: int = 20) -> list[Delivery]:
    rows = await session.scalars(
        select(Delivery)
        .where(Delivery.status == DeliveryStatus.pending)
        .order_by(Delivery.id)
        .with_for_update(skip_locked=True)
        .limit(limit)
    )
    return list(rows)


async def run_delivery_worker(bot: Bot, session_factory: async_sessionmaker[AsyncSession]) -> None:
    while True:
        async with session_factory() as session:
            batch = await fetch_pending_deliveries(session)
            for delivery in batch:
                await _send_delivery(bot, session, delivery)
            await session.commit()
        await asyncio.sleep(0.7)


def _post_actions_keyboard(post_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text='👍', callback_data=f'react:{post_id}:👍'),
                InlineKeyboardButton(text='❤️', callback_data=f'react:{post_id}:❤️'),
                InlineKeyboardButton(text='🔥', callback_data=f'react:{post_id}:🔥'),
            ],
            [InlineKeyboardButton(text='↩️ Ответить', callback_data=f'reply_post:{post_id}')],
            [InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')],
        ]
    )


async def _send_delivery(bot: Bot, session: AsyncSession, delivery: Delivery) -> None:
    post = await session.get(Post, delivery.post_id)
    recipient = await session.get(User, delivery.recipient_id)
    if not post or not recipient:
        delivery.status = DeliveryStatus.failed
        delivery.last_error = 'post or recipient not found'
        return

    owner = await session.get(User, post.owner_id)
    category = await session.get(Category, post.category_id) if post.category_id else None
    category_name = category.name if category else 'Офтоп'
    text = f'{owner.full_name if owner else post.owner_id} · {category_name}\n\n{post.text}\n\nНастроить подписку: ⭐️ Подписки'

    for attempt in range(3):
        try:
            await bot.send_message(
                recipient.tg_id,
                text,
                reply_markup=_post_actions_keyboard(post.id),
            )
            delivery.status = DeliveryStatus.sent
            delivery.sent_at = datetime.utcnow()
            logger.info('delivery sent id=%s recipient=%s', delivery.id, recipient.id)
            return
        except TelegramRetryAfter as exc:
            wait_seconds = int(getattr(exc, 'retry_after', 1))
            logger.info('delivery retry id=%s wait=%ss', delivery.id, wait_seconds)
            await asyncio.sleep(wait_seconds)
        except TelegramForbiddenError as exc:
            delivery.status = DeliveryStatus.failed
            delivery.last_error = str(exc)
            subscription = await session.scalar(
                select(Subscription).where(
                    and_(
                        Subscription.publisher_id == post.owner_id,
                        Subscription.subscriber_id == recipient.id,
                    )
                )
            )
            if subscription:
                subscription.status = SubscriptionStatus.inactive
            logger.warning('delivery forbidden id=%s recipient=%s', delivery.id, recipient.id)
            return
        except Exception as exc:  # noqa: BLE001
            delivery.last_error = str(exc)
            logger.warning('delivery failed attempt=%s id=%s', attempt + 1, delivery.id)
            await asyncio.sleep(1)

    delivery.status = DeliveryStatus.failed
