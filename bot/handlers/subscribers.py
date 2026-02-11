from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.keyboards.subscriptions import categories_toggle_keyboard
from bot.keyboards.common import menu_inline_keyboard
from cyberwave.db import SessionLocal
from cyberwave.models import Subscription
from cyberwave.services.subscriptions import (
    get_publisher_subscription_by_index,
    list_categories_for_subscription,
    list_subscribers_for_publisher,
    toggle_subscription_block,
    upsert_subscription_category,
)
from cyberwave.services.users import get_or_create_user

router = Router()


class SubsManageState(StatesGroup):
    waiting_number = State()


@router.message(F.text == '👥 Подписчики')
async def subscribers_list(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        pairs = await list_subscribers_for_publisher(session, owner.id)
        lines = []
        for idx, (sub, user) in enumerate(pairs, 1):
            cats = await list_categories_for_subscription(session, sub)
            enabled = ', '.join(cat.name for cat, is_on in cats if is_on) or '—'
            lines.append(f"{idx}) @{user.username or user.full_name} — категории: {enabled}")

    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text='Изменить', callback_data='subs_edit')]]
    )
    await message.answer('\n'.join(lines) if lines else 'Подписчиков пока нет', reply_markup=kb)
    await state.set_state(SubsManageState.waiting_number)


@router.callback_query(F.data == 'subs_edit')
async def subs_edit_prompt(callback: CallbackQuery) -> None:
    await callback.message.answer('Введите номер подписчика')
    await callback.answer()


@router.message(SubsManageState.waiting_number)
async def subs_select(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text or not message.text.isdigit():
        await message.answer('Введите номер цифрой')
        return
    idx = int(message.text)
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        payload = await get_publisher_subscription_by_index(session, owner.id, idx)
        if not payload:
            await message.answer('Подписчик не найден')
            return
        subscription, user = payload
        categories = await list_categories_for_subscription(session, subscription)

    await state.update_data(manage_subscription_id=subscription.id)
    items = [(cat.id, cat.name, enabled) for cat, enabled in categories]
    await message.answer(
        f'Управление подписчиком: {user.full_name}',
        reply_markup=categories_toggle_keyboard(items, done_callback='subs_done', block_callback='subs_block', toggle_prefix='subs_toggle'),
    )


@router.callback_query(F.data == 'subs_block')
async def subs_block_toggle(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    sub_id = data.get('manage_subscription_id')
    if not sub_id:
        await callback.answer('Сначала выберите подписчика')
        return
    async with SessionLocal() as session:
        subscription = await session.get(Subscription, sub_id)
        if not subscription:
            await callback.answer('Не найдено', show_alert=True)
            return
        subscription = await toggle_subscription_block(session, subscription)
    await callback.answer(f'Статус: {subscription.status.value}')


@router.callback_query(F.data.startswith('subs_toggle:'))
async def subs_toggle_cat(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    sub_id = data.get('manage_subscription_id')
    if not sub_id:
        return
    cat_id = int(callback.data.split(':')[1])
    async with SessionLocal() as session:
        subscription = await session.get(Subscription, sub_id)
        if not subscription:
            await callback.answer('Не найдено', show_alert=True)
            return
        categories = await list_categories_for_subscription(session, subscription)
        current = next((enabled for cat, enabled in categories if cat.id == cat_id), False)
        await upsert_subscription_category(session, subscription.id, cat_id, not current)
        categories = await list_categories_for_subscription(session, subscription)
    items = [(cat.id, cat.name, enabled) for cat, enabled in categories]
    await callback.message.edit_reply_markup(
        reply_markup=categories_toggle_keyboard(items, done_callback='subs_done', block_callback='subs_block', toggle_prefix='subs_toggle')
    )
    await callback.answer('Обновлено')


@router.callback_query(F.data == 'subs_done')
async def subs_done(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer('Готово')
