from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberwave.models import AccessLevel, Category, Subscription, SubscriptionCategory, SubscriptionStatus, User


async def get_user_by_profile_token(session: AsyncSession, token: str) -> User | None:
    return await session.scalar(select(User).where(User.profile_token == token))


async def get_category_by_token(session: AsyncSession, token: str) -> Category | None:
    return await session.scalar(select(Category).where(Category.token == token, Category.is_deleted.is_(False)))


async def get_or_create_subscription(
    session: AsyncSession,
    subscriber_id: int,
    publisher_id: int,
) -> Subscription:
    subscription = await session.scalar(
        select(Subscription).where(
            Subscription.subscriber_id == subscriber_id,
            Subscription.publisher_id == publisher_id,
        )
    )
    if subscription:
        if subscription.status != SubscriptionStatus.active:
            subscription.status = SubscriptionStatus.active
            await session.commit()
        return subscription

    subscription = Subscription(
        subscriber_id=subscriber_id,
        publisher_id=publisher_id,
        status=SubscriptionStatus.active,
    )
    session.add(subscription)
    await session.commit()
    await session.refresh(subscription)
    return subscription


async def upsert_subscription_category(
    session: AsyncSession,
    subscription_id: int,
    category_id: int,
    enabled: bool,
) -> None:
    row = await session.scalar(
        select(SubscriptionCategory).where(
            SubscriptionCategory.subscription_id == subscription_id,
            SubscriptionCategory.category_id == category_id,
        )
    )
    if row:
        row.enabled = enabled
    else:
        session.add(
            SubscriptionCategory(
                subscription_id=subscription_id,
                category_id=category_id,
                enabled=enabled,
            )
        )
    await session.commit()


async def list_subscribable_categories(session: AsyncSession, publisher_id: int) -> list[Category]:
    result = await session.scalars(
        select(Category).where(
            Category.owner_id == publisher_id,
            Category.is_deleted.is_(False),
            Category.access_level == AccessLevel.subscribers,
        )
    )
    return list(result)


async def list_subscriptions_for_user(session: AsyncSession, subscriber_id: int) -> list[Subscription]:
    result = await session.scalars(
        select(Subscription)
        .where(Subscription.subscriber_id == subscriber_id, Subscription.status == SubscriptionStatus.active)
        .order_by(Subscription.id)
    )
    return list(result)


async def get_subscription_with_owner(
    session: AsyncSession, subscriber_id: int, index: int
) -> tuple[Subscription, User] | None:
    rows = await session.execute(
        select(Subscription, User)
        .join(User, User.id == Subscription.publisher_id)
        .where(
            Subscription.subscriber_id == subscriber_id,
            Subscription.status == SubscriptionStatus.active,
        )
        .order_by(Subscription.id)
    )
    items = rows.all()
    if index < 1 or index > len(items):
        return None
    return items[index - 1]


async def list_categories_for_subscription(
    session: AsyncSession,
    subscription: Subscription,
) -> list[tuple[Category, bool]]:
    rows = await session.execute(
        select(Category, SubscriptionCategory.enabled)
        .outerjoin(
            SubscriptionCategory,
            and_(
                SubscriptionCategory.category_id == Category.id,
                SubscriptionCategory.subscription_id == subscription.id,
            ),
        )
        .where(
            Category.owner_id == subscription.publisher_id,
            Category.is_deleted.is_(False),
            Category.access_level.in_([AccessLevel.subscribers, AccessLevel.link]),
        )
        .order_by(Category.id)
    )
    return [(cat, bool(enabled)) for cat, enabled in rows.all()]


async def list_subscribers_for_publisher(session: AsyncSession, publisher_id: int) -> list[tuple[Subscription, User]]:
    rows = await session.execute(
        select(Subscription, User)
        .join(User, User.id == Subscription.subscriber_id)
        .where(Subscription.publisher_id == publisher_id)
        .order_by(Subscription.id)
    )
    return rows.all()


async def get_publisher_subscription_by_index(
    session: AsyncSession,
    publisher_id: int,
    index: int,
) -> tuple[Subscription, User] | None:
    items = await list_subscribers_for_publisher(session, publisher_id)
    if index < 1 or index > len(items):
        return None
    return items[index - 1]


async def toggle_subscription_block(session: AsyncSession, subscription: Subscription) -> Subscription:
    subscription.status = (
        SubscriptionStatus.blocked
        if subscription.status != SubscriptionStatus.blocked
        else SubscriptionStatus.active
    )
    await session.commit()
    return subscription
