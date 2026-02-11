from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.keyboards.common import menu_inline_keyboard
from bot.keyboards.pagination import paginated_keyboard
from cyberwave.db import SessionLocal
from cyberwave.models import Subscription
from cyberwave.services.subscriptions import (
    list_categories_for_subscription,
    list_subscribers_for_publisher,
    upsert_subscription_category,
)
from cyberwave.services.users import get_or_create_user

router = Router()


def _slice(items: list, page: int, size: int = 10) -> list:
    return items[page * size : (page + 1) * size]


@router.message(F.text == '👥 Подписчики')
async def subscribers_list(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    await state.clear()
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        pairs = await list_subscribers_for_publisher(session, owner.id)
    if not pairs:
        await message.answer('Пусто. Подписчиков пока нет.', reply_markup=menu_inline_keyboard())
        return
    items = [(s.id, u.full_name, u.username) for s, u in pairs]
    await state.update_data(subscriber_items=items, subscriber_page=0)
    page_items = _slice(items, 0)
    text = '\n'.join(f"{i}) @{u or '-'} ({name})" for i, (_, name, u) in enumerate(page_items, 1))
    kb = paginated_keyboard(0, (len(items)-1)//10 + 1, 'subs_open', 'subs_page', len(page_items))
    await message.answer(f'Подписчики\n\n{text}', reply_markup=kb)


@router.callback_query(F.data.startswith('subs_page:'))
async def subscribers_page(callback: CallbackQuery, state: FSMContext) -> None:
    page = int(callback.data.split(':')[1])
    items = (await state.get_data()).get('subscriber_items', [])
    page_items = _slice(items, page)
    text = '\n'.join(f"{i}) @{u or '-'} ({name})" for i, (_, name, u) in enumerate(page_items, 1))
    kb = paginated_keyboard(page, (len(items)-1)//10 + 1, 'subs_open', 'subs_page', len(page_items))
    await state.update_data(subscriber_page=page)
    await callback.message.edit_text(f'Подписчики\n\n{text}', reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith('subs_open:'))
async def subscribers_open(callback: CallbackQuery, state: FSMContext) -> None:
    idx = int(callback.data.split(':')[1]) - 1
    data = await state.get_data()
    page = data.get('subscriber_page', 0)
    items = data.get('subscriber_items', [])
    page_items = _slice(items, page)
    if idx < 0 or idx >= len(page_items):
        await callback.answer('Нет такого номера', show_alert=True)
        return
    sub_id, name, _ = page_items[idx]
    await state.update_data(active_subscriber_subscription=sub_id)
    async with SessionLocal() as session:
        sub = await session.get(Subscription, sub_id)
        cats = await list_categories_for_subscription(session, sub, include_private=True) if sub else []
    rows = [[InlineKeyboardButton(text=f"{'✅' if en else '❌'} {cat.name}", callback_data=f'subs_toggle:{cat.id}')] for cat, en in cats]
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await callback.message.edit_text(f'Категории подписчика {name}', reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data.startswith('subs_toggle:'))
async def subscribers_toggle(callback: CallbackQuery, state: FSMContext) -> None:
    sub_id = (await state.get_data()).get('active_subscriber_subscription')
    if not sub_id:
        await callback.answer('Сначала откройте подписчика')
        return
    cat_id = int(callback.data.split(':')[1])
    async with SessionLocal() as session:
        sub = await session.get(Subscription, sub_id)
        if not sub:
            await callback.answer('Подписка не найдена', show_alert=True)
            return
        cats = await list_categories_for_subscription(session, sub, include_private=True)
        current = next((en for cat, en in cats if cat.id == cat_id), False)
        await upsert_subscription_category(session, sub.id, cat_id, not current)
        cats = await list_categories_for_subscription(session, sub, include_private=True)
    rows = [[InlineKeyboardButton(text=f"{'✅' if en else '❌'} {cat.name}", callback_data=f'subs_toggle:{cat.id}')] for cat, en in cats]
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await callback.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer('Обновлено')
