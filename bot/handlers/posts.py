from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import func, select

from bot.keyboards.common import menu_inline_keyboard
from cyberwave.db import SessionLocal
from cyberwave.models import Category, Post, Reaction
from cyberwave.services.access import list_categories
from cyberwave.services.users import get_or_create_user

router = Router()


class MyPostsState(StatesGroup):
    waiting_number = State()
    waiting_new_category = State()


@router.message(F.text == '🗂 Мои посты')
async def my_posts_menu(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    await state.clear()
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        posts = list(
            await session.scalars(
                select(Post).where(Post.owner_id == user.id).order_by(Post.id.desc()).limit(10)
            )
        )
    if not posts:
        await message.answer('Постов пока нет.', reply_markup=menu_inline_keyboard())
        return
    lines = []
    for idx, post in enumerate(posts, 1):
        label = 'Офтоп' if post.is_offtopic else f'Категория #{post.category_id}'
        lines.append(f'{idx}) {label} · {post.created_at:%Y-%m-%d} · {post.text[:40]}')
    await state.set_state(MyPostsState.waiting_number)
    await state.update_data(post_ids=[p.id for p in posts])
    await message.answer('Ваши посты:\n' + '\n'.join(lines) + '\n\nВведите номер:', reply_markup=menu_inline_keyboard())


@router.message(MyPostsState.waiting_number)
async def my_posts_pick(message: Message, state: FSMContext) -> None:
    if not message.text or not message.text.isdigit():
        await message.answer('Введите номер поста.', reply_markup=menu_inline_keyboard())
        return
    index = int(message.text) - 1
    data = await state.get_data()
    ids = data.get('post_ids', [])
    if index < 0 or index >= len(ids):
        await message.answer('Неверный номер.', reply_markup=menu_inline_keyboard())
        return
    post_id = ids[index]
    await state.update_data(active_post_id=post_id)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text='Открыть', callback_data='mypost_open')],
            [InlineKeyboardButton(text='Удалить', callback_data='mypost_delete')],
            [InlineKeyboardButton(text='Сменить категорию', callback_data='mypost_change_category')],
            [InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')],
        ]
    )
    await message.answer('Действие с постом:', reply_markup=kb)


@router.callback_query(F.data == 'mypost_open')
async def mypost_open(callback, state: FSMContext) -> None:  # type: ignore[no-untyped-def]
    data = await state.get_data()
    post_id = data.get('active_post_id')
    if not post_id:
        await callback.answer('Пост не выбран')
        return
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            await callback.answer('Не найден', show_alert=True)
            return
        reaction_rows = await session.execute(
            select(Reaction.emoji, func.count(Reaction.id)).where(Reaction.post_id == post.id).group_by(Reaction.emoji)
        )
        agg = {'👍': 0, '❤️': 0, '🔥': 0}
        for emoji, count in reaction_rows:
            agg[emoji] = count
        await callback.message.answer(
            f'Пост #{post.id}\n\n{post.text}\n\n👍 {agg["👍"]} ❤️ {agg["❤️"]} 🔥 {agg["🔥"]}',
            reply_markup=menu_inline_keyboard(),
        )
    await callback.answer()


@router.callback_query(F.data == 'mypost_delete')
async def mypost_delete(callback, state: FSMContext) -> None:  # type: ignore[no-untyped-def]
    data = await state.get_data()
    post_id = data.get('active_post_id')
    if not post_id:
        await callback.answer('Пост не выбран')
        return
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if post:
            await session.delete(post)
            await session.commit()
    await callback.message.answer('Удалено ✅', reply_markup=menu_inline_keyboard())
    await callback.answer()


@router.callback_query(F.data == 'mypost_change_category')
async def mypost_change_category(callback, state: FSMContext) -> None:  # type: ignore[no-untyped-def]
    if not callback.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        categories = await list_categories(session, user.id)
    rows = [[InlineKeyboardButton(text='Офтоп', callback_data='mypost_set:0')]]
    rows += [[InlineKeyboardButton(text=cat.name, callback_data=f'mypost_set:{cat.id}')] for cat in categories]
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await callback.message.answer('Выберите категорию:', reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data.startswith('mypost_set:'))
async def mypost_set_category(callback, state: FSMContext) -> None:  # type: ignore[no-untyped-def]
    data = await state.get_data()
    post_id = data.get('active_post_id')
    if not post_id:
        await callback.answer('Пост не выбран')
        return
    target = int(callback.data.split(':')[1])
    async with SessionLocal() as session:
        post = await session.get(Post, post_id)
        if not post:
            await callback.answer('Не найден', show_alert=True)
            return
        if target == 0:
            post.category_id = None
            post.is_offtopic = True
        else:
            cat = await session.get(Category, target)
            if not cat:
                await callback.answer('Категория не найдена', show_alert=True)
                return
            post.category_id = target
            post.is_offtopic = False
        await session.commit()
    await callback.message.answer('Категория обновлена ✅', reply_markup=menu_inline_keyboard())
    await callback.answer()
