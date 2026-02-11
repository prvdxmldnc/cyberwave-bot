from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.keyboards.access import categories_keyboard, category_manage_keyboard
from bot.keyboards.common import menu_inline_keyboard
from cyberwave.db import SessionLocal
from cyberwave.services.access import (
    create_category,
    delete_category,
    get_category,
    list_categories,
    rename_category,
    switch_access_level,
)
from cyberwave.services.users import get_or_create_user

router = Router()


class CategoryState(StatesGroup):
    creating = State()
    renaming = State()


@router.message(F.text == '⚙️ Доступ')
async def access_menu(message: Message) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(
            session,
            message.from_user.id,
            message.from_user.username,
            message.from_user.full_name,
        )
        categories = await list_categories(session, user.id)
    await message.answer('Ваши категории:', reply_markup=categories_keyboard(categories))


@router.callback_query(F.data == 'cat_add')
async def category_add(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(CategoryState.creating)
    await callback.message.answer('Введите название новой категории:')
    await callback.answer()


@router.message(CategoryState.creating)
async def category_create(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(
            session,
            message.from_user.id,
            message.from_user.username,
            message.from_user.full_name,
        )
        category = await create_category(session, user.id, message.text or 'Новая категория')
    await state.clear()
    await message.answer(
        f'Категория создана: {category.name}',
        reply_markup=category_manage_keyboard(category),
    )


@router.callback_query(F.data.startswith('cat_open:'))
async def category_open(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    category_id = int(callback.data.split(':')[1])
    async with SessionLocal() as session:
        user = await get_or_create_user(
            session,
            callback.from_user.id,
            callback.from_user.username,
            callback.from_user.full_name,
        )
        category = await get_category(session, user.id, category_id)
    if not category:
        await callback.answer('Категория не найдена', show_alert=True)
        return
    await callback.message.edit_text(
        f'Категория: {category.name}',
        reply_markup=category_manage_keyboard(category),
    )
    await callback.answer()


@router.callback_query(F.data.startswith('cat_rename:'))
async def category_rename_prompt(callback: CallbackQuery, state: FSMContext) -> None:
    category_id = int(callback.data.split(':')[1])
    await state.set_state(CategoryState.renaming)
    await state.update_data(category_id=category_id)
    await callback.message.answer('Введите новое имя категории:')
    await callback.answer()


@router.message(CategoryState.renaming)
async def category_rename_submit(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    category_id = int(data['category_id'])
    async with SessionLocal() as session:
        user = await get_or_create_user(
            session,
            message.from_user.id,
            message.from_user.username,
            message.from_user.full_name,
        )
        category = await get_category(session, user.id, category_id)
        if not category:
            await message.answer('Категория не найдена')
            await state.clear()
            return
        await rename_category(session, category, message.text or category.name)
        await message.answer('Переименовано', reply_markup=category_manage_keyboard(category))
    await state.clear()


@router.callback_query(F.data.startswith('cat_delete:'))
async def category_delete_action(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    category_id = int(callback.data.split(':')[1])
    async with SessionLocal() as session:
        user = await get_or_create_user(
            session,
            callback.from_user.id,
            callback.from_user.username,
            callback.from_user.full_name,
        )
        category = await get_category(session, user.id, category_id)
        if not category:
            await callback.answer('Категория не найдена', show_alert=True)
            return
        await delete_category(session, category)
        categories = await list_categories(session, user.id)
    await callback.message.edit_text('Категория удалена', reply_markup=menu_inline_keyboard())
    await callback.message.answer('Ваши категории:', reply_markup=categories_keyboard(categories))
    await callback.answer()


@router.callback_query(F.data.startswith('cat_access:'))
async def category_access_switch(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    category_id = int(callback.data.split(':')[1])
    async with SessionLocal() as session:
        user = await get_or_create_user(
            session,
            callback.from_user.id,
            callback.from_user.username,
            callback.from_user.full_name,
        )
        category = await get_category(session, user.id, category_id)
        if not category:
            await callback.answer('Категория не найдена', show_alert=True)
            return
        category = await switch_access_level(session, category)
    await callback.message.edit_reply_markup(reply_markup=category_manage_keyboard(category))
    await callback.answer('Уровень доступа обновлен')


@router.callback_query(F.data == 'cat_back')
async def category_back(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(
            session,
            callback.from_user.id,
            callback.from_user.username,
            callback.from_user.full_name,
        )
        categories = await list_categories(session, user.id)
    await callback.message.edit_text('Ваши категории:', reply_markup=categories_keyboard(categories))
    await callback.answer()
