import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberwave.models import AccessLevel, Category
from cyberwave.services.rules import next_access_level


async def list_categories(session: AsyncSession, owner_id: int) -> list[Category]:
    result = await session.scalars(
        select(Category)
        .where(Category.owner_id == owner_id, Category.is_deleted.is_(False))
        .order_by(Category.id)
    )
    return list(result)


async def create_category(session: AsyncSession, owner_id: int, name: str) -> Category:
    category = Category(owner_id=owner_id, name=name, token=secrets.token_urlsafe(10))
    session.add(category)
    await session.commit()
    await session.refresh(category)
    return category


async def get_category(session: AsyncSession, owner_id: int, category_id: int) -> Category | None:
    return await session.scalar(
        select(Category).where(
            Category.id == category_id,
            Category.owner_id == owner_id,
            Category.is_deleted.is_(False),
        )
    )


async def rename_category(session: AsyncSession, category: Category, new_name: str) -> None:
    category.name = new_name
    await session.commit()


async def delete_category(session: AsyncSession, category: Category) -> None:
    category.is_deleted = True
    await session.commit()


async def switch_access_level(session: AsyncSession, category: Category) -> Category:
    category.access_level = AccessLevel(next_access_level(category.access_level.value))
    await session.commit()
    return category
