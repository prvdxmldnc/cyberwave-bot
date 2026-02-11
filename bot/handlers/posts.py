from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import func, select

from bot.keyboards.common import menu_inline_keyboard
from bot.keyboards.pagination import paginated_keyboard
from cyberwave.db import SessionLocal
from cyberwave.models import Category, Post, Reaction
from cyberwave.services.access import list_categories
from cyberwave.services.users import get_or_create_user

router = Router()


def _slice(items: list, page: int, size: int = 10) -> list:
    return items[page * size : (page + 1) * size]


@router.message(F.text == '🗂 Мои посты')
async def my_posts_menu(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    await state.clear()
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        posts = list(await session.scalars(select(Post).where(Post.owner_id == user.id).order_by(Post.id.desc()).limit(100)))
    if not posts:
        await message.answer('Пусто. Создайте первый пост.', reply_markup=menu_inline_keyboard())
        return
    items = [(p.id, p.text, p.category_id, p.is_offtopic, p.created_at.strftime('%Y-%m-%d')) for p in posts]
    await state.update_data(post_items=items, post_page=0)
    page_items = _slice(items, 0)
    text = '\n'.join(f"{i}) {'Офтоп' if it[3] else f'Кат#{it[2]}'} · {it[4]} · {it[1][:35]}" for i, it in enumerate(page_items, 1))
    kb = paginated_keyboard(0, (len(items)-1)//10 + 1, 'mypost_open', 'mypost_page', len(page_items))
    await message.answer(f'Мои посты\n\n{text}', reply_markup=kb)


@router.callback_query(F.data.startswith('mypost_page:'))
async def mypost_page(callback: CallbackQuery, state: FSMContext) -> None:
    page = int(callback.data.split(':')[1])
    items = (await state.get_data()).get('post_items', [])
    page_items = _slice(items, page)
    text = '\n'.join(f"{i}) {'Офтоп' if it[3] else f'Кат#{it[2]}'} · {it[4]} · {it[1][:35]}" for i, it in enumerate(page_items, 1))
    kb = paginated_keyboard(page, (len(items)-1)//10 + 1, 'mypost_open', 'mypost_page', len(page_items))
    await state.update_data(post_page=page)
    await callback.message.edit_text(f'Мои посты\n\n{text}', reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith('mypost_open:'))
async def mypost_open(callback: CallbackQuery, state: FSMContext) -> None:
    idx = int(callback.data.split(':')[1]) - 1
    data = await state.get_data()
    page_items = _slice(data.get('post_items', []), data.get('post_page', 0))
    if idx < 0 or idx >= len(page_items):
        await callback.answer('Нет такого номера', show_alert=True)
        return
    post_id = page_items[idx][0]
    await state.update_data(active_post_id=post_id)
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            await callback.answer('Не найден', show_alert=True)
            return
        category = await session.get(Category, post.category_id) if post.category_id else None
        reaction_rows = await session.execute(select(Reaction.emoji, func.count(Reaction.id)).where(Reaction.post_id == post.id).group_by(Reaction.emoji))
        agg = {'👍': 0, '❤️': 0, '🔥': 0}
        for emoji, count in reaction_rows:
            agg[emoji] = count
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='Удалить', callback_data='mypost_delete')],[InlineKeyboardButton(text='Сменить категорию', callback_data='mypost_change_category')],[InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')]])
    await callback.message.edit_text(f"Пост #{post.id}\nКатегория: {category.name if category else 'Офтоп'}\n\n{post.text}\n\n👍 {agg['👍']} ❤️ {agg['❤️']} 🔥 {agg['🔥']}", reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == 'mypost_delete')
async def mypost_delete(callback: CallbackQuery, state: FSMContext) -> None:
    post_id = (await state.get_data()).get('active_post_id')
    if not post_id:
        await callback.answer('Пост не выбран')
        return
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if post:
            await session.delete(post)
            await session.commit()
    await callback.message.edit_text('Удалено ✅', reply_markup=menu_inline_keyboard())
    await callback.answer()


@router.callback_query(F.data == 'mypost_change_category')
async def mypost_change_category(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        categories = await list_categories(session, user.id)
    rows = [[InlineKeyboardButton(text='Офтоп', callback_data='mypost_set:0')]]
    rows += [[InlineKeyboardButton(text=cat.name, callback_data=f'mypost_set:{cat.id}')] for cat in categories]
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await callback.message.edit_text('Выберите категорию:', reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data.startswith('mypost_set:'))
async def mypost_set_category(callback: CallbackQuery, state: FSMContext) -> None:
    post_id = (await state.get_data()).get('active_post_id')
    if not post_id:
        await callback.answer('Пост не выбран')
        return
    target = int(callback.data.split(':')[1])
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            await callback.answer('Не найден', show_alert=True)
            return
        post.is_offtopic = target == 0
        post.category_id = None if target == 0 else target
        await session.commit()
    await callback.message.edit_text('Категория обновлена ✅', reply_markup=menu_inline_keyboard())
    await callback.answer()
