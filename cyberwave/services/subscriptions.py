from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberwave.models import (
    AccessLevel,
    AccessRequest,
    AccessRequestStatus,
    Category,
    Subscription,
    SubscriptionCategory,
    SubscriptionStatus,
    User,
)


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


async def list_owner_categories(
    session: AsyncSession,
    owner_id: int,
    levels: list[AccessLevel] | None = None,
) -> list[Category]:
    query = select(Category).where(Category.owner_id == owner_id, Category.is_deleted.is_(False))
    if levels:
        query = query.where(Category.access_level.in_(levels))
    return list(await session.scalars(query.order_by(Category.id)))


async def list_subscriptions_for_user(session: AsyncSession, subscriber_id: int) -> list[tuple[Subscription, User]]:
    rows = await session.execute(
        select(Subscription, User)
        .join(User, User.id == Subscription.publisher_id)
        .where(
            Subscription.subscriber_id == subscriber_id,
            Subscription.status == SubscriptionStatus.active,
        )
        .order_by(Subscription.id.desc())
    )
    return rows.all()


async def list_subscribers_for_publisher(session: AsyncSession, publisher_id: int) -> list[tuple[Subscription, User]]:
    rows = await session.execute(
        select(Subscription, User)
        .join(User, User.id == Subscription.subscriber_id)
        .where(Subscription.publisher_id == publisher_id)
        .order_by(Subscription.id.desc())
    )
    return rows.all()


async def list_categories_for_subscription(
    session: AsyncSession,
    subscription: Subscription,
    include_private: bool = False,
) -> list[tuple[Category, bool]]:
    allowed_levels = [AccessLevel.subscribers, AccessLevel.link]
    if include_private:
        allowed_levels.append(AccessLevel.private)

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
            Category.access_level.in_(allowed_levels),
        )
        .order_by(Category.id)
    )
    return [(cat, bool(enabled)) for cat, enabled in rows.all()]


async def create_access_request(session: AsyncSession, requester_id: int, owner_id: int) -> AccessRequest:
    request = AccessRequest(
        requester_id=requester_id,
        owner_id=owner_id,
        status=AccessRequestStatus.pending,
    )
    session.add(request)
    await session.commit()
    await session.refresh(request)
    return request


async def list_pending_access_requests(session: AsyncSession, owner_id: int) -> list[tuple[AccessRequest, User]]:
    rows = await session.execute(
        select(AccessRequest, User)
        .join(User, User.id == AccessRequest.requester_id)
        .where(AccessRequest.owner_id == owner_id, AccessRequest.status == AccessRequestStatus.pending)
        .order_by(desc(AccessRequest.id))
    )
    return rows.all()
