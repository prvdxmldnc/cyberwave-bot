from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.keyboards.common import menu_inline_keyboard
from bot.keyboards.pagination import paginated_keyboard
from cyberwave.db import SessionLocal
from cyberwave.models import AccessLevel, AccessRequest, AccessRequestStatus, Subscription
from cyberwave.services.subscriptions import (
    create_access_request,
    get_category_by_token,
    get_or_create_subscription,
    get_user_by_profile_token,
    list_categories_for_subscription,
    list_owner_categories,
    list_subscriptions_for_user,
    upsert_subscription_category,
)
from cyberwave.services.users import get_or_create_user

router = Router()


class SubState(StatesGroup):
    onboarding = State()


async def _render_onboarding(callback_message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    owner_id = data['owner_id']
    selected: set[int] = set(data.get('selected_categories', []))
    async with SessionLocal() as session:
        cats = await list_owner_categories(session, owner_id, [AccessLevel.subscribers])
    rows = [
        [InlineKeyboardButton(text=f"{'✅' if c.id in selected else '❌'} {c.name}", callback_data=f'onb_toggle:{c.id}')]
        for c in cats
    ]
    rows.append([InlineKeyboardButton(text='🔒 Запросить доступ к приватным', callback_data='onb_request_private')])
    rows.append([InlineKeyboardButton(text='✅ Подтвердить', callback_data='onb_confirm')])
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await callback_message.edit_text(
        f'Выбор категорий\nВыбрано: {len(selected)}/{len(cats)}',
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )


async def handle_start_profile(message: Message, token: str) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        me = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        owner = await get_user_by_profile_token(session, token)
    if not owner or owner.id == me.id:
        await message.answer('Профиль не найден', reply_markup=menu_inline_keyboard())
        return
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='Подписаться', callback_data=f'onb_start:{owner.id}')],[InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')]])
    await message.answer(f'Профиль автора: {owner.full_name}', reply_markup=kb)


async def handle_start_category(message: Message, token: str) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        me = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        category = await get_category_by_token(session, token)
        if not category:
            await message.answer('Категория не найдена', reply_markup=menu_inline_keyboard())
            return
        sub = await get_or_create_subscription(session, me.id, category.owner_id)
        await upsert_subscription_category(session, sub.id, category.id, True)
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='⚙️ Настроить подписку', callback_data=f'open_sub_owner:{category.owner_id}')],[InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')]])
    await message.answer('Категория подключена ✅', reply_markup=kb)


@router.callback_query(F.data.startswith('onb_start:'))
async def onb_start(callback: CallbackQuery, state: FSMContext) -> None:
    owner_id = int(callback.data.split(':')[1])
    await state.set_state(SubState.onboarding)
    await state.update_data(owner_id=owner_id, selected_categories=[])
    await _render_onboarding(callback.message, state)
    await callback.answer()


@router.callback_query(SubState.onboarding, F.data.startswith('onb_toggle:'))
async def onb_toggle(callback: CallbackQuery, state: FSMContext) -> None:
    category_id = int(callback.data.split(':')[1])
    data = await state.get_data()
    selected = set(data.get('selected_categories', []))
    if category_id in selected:
        selected.remove(category_id)
    else:
        selected.add(category_id)
    await state.update_data(selected_categories=list(selected))
    await _render_onboarding(callback.message, state)
    await callback.answer()


@router.callback_query(SubState.onboarding, F.data == 'onb_request_private')
async def onb_request_private(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    owner_id = (await state.get_data())['owner_id']
    async with SessionLocal() as session:
        me = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        await create_access_request(session, me.id, owner_id)
    await callback.answer('Запрос отправлен')


@router.callback_query(SubState.onboarding, F.data == 'onb_confirm')
async def onb_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    data = await state.get_data()
    owner_id = data['owner_id']
    selected = list(set(data.get('selected_categories', [])))
    async with SessionLocal() as session:
        me = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        sub = await get_or_create_subscription(session, me.id, owner_id)
        for cat_id in selected:
            await upsert_subscription_category(session, sub.id, cat_id, True)
    await state.clear()
    await callback.message.answer('Подписка сохранена ✅', reply_markup=menu_inline_keyboard())
    await callback.answer()


def _slice(items: list, page: int, size: int = 10) -> list:
    return items[page * size : (page + 1) * size]


@router.message(F.text == '⭐️ Подписки')
async def subscriptions_menu(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    await state.clear()
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        pairs = await list_subscriptions_for_user(session, user.id)
    if not pairs:
        await message.answer('Пусто. Подпишитесь по ссылке автора.', reply_markup=menu_inline_keyboard())
        return
    await state.update_data(sub_items=[(s.id, o.full_name) for s, o in pairs], sub_page=0)
    page_items = _slice(pairs, 0)
    text = '\n'.join(f'{i}) {owner.full_name}' for i, (_, owner) in enumerate(page_items, 1))
    kb = paginated_keyboard(0, (len(pairs)-1)//10 + 1, 'sub_open', 'sub_page', len(page_items))
    await message.answer(f'Подписки\n\n{text}', reply_markup=kb)


@router.callback_query(F.data.startswith('sub_page:'))
async def subscriptions_page(callback: CallbackQuery, state: FSMContext) -> None:
    page = int(callback.data.split(':')[1])
    data = await state.get_data()
    items = data.get('sub_items', [])
    page_items = _slice(items, page)
    text = '\n'.join(f'{i}) {name}' for i, (_, name) in enumerate(page_items, 1))
    kb = paginated_keyboard(page, (len(items)-1)//10 + 1, 'sub_open', 'sub_page', len(page_items))
    await state.update_data(sub_page=page)
    await callback.message.edit_text(f'Подписки\n\n{text}', reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith('sub_open:'))
async def subscriptions_open(callback: CallbackQuery, state: FSMContext) -> None:
    idx = int(callback.data.split(':')[1]) - 1
    data = await state.get_data()
    page = data.get('sub_page', 0)
    items = data.get('sub_items', [])
    page_items = _slice(items, page)
    if idx < 0 or idx >= len(page_items):
        await callback.answer('Нет такого номера', show_alert=True)
        return
    sub_id, owner_name = page_items[idx]
    await state.update_data(active_sub_id=sub_id)

    async with SessionLocal() as session:
        sub = await session.get(Subscription, sub_id)
        categories = await list_categories_for_subscription(session, sub, include_private=False) if sub else []

    rows = [[InlineKeyboardButton(text=f"{'✅' if en else '❌'} {cat.name}", callback_data=f'sub_toggle:{cat.id}')] for cat, en in categories]
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await callback.message.edit_text(f'Управление подпиской на {owner_name}', reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(F.data.startswith('sub_toggle:'))
async def sub_toggle(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    sub_id = data.get('active_sub_id')
    if not sub_id:
        await callback.answer('Сначала откройте подписку')
        return
    cat_id = int(callback.data.split(':')[1])
    async with SessionLocal() as session:
        sub = await session.get(Subscription, sub_id)
        if not sub:
            await callback.answer('Подписка не найдена', show_alert=True)
            return
        cats = await list_categories_for_subscription(session, sub, include_private=False)
        current = next((en for cat, en in cats if cat.id == cat_id), False)
        await upsert_subscription_category(session, sub.id, cat_id, not current)
        cats = await list_categories_for_subscription(session, sub, include_private=False)
    rows = [[InlineKeyboardButton(text=f"{'✅' if en else '❌'} {cat.name}", callback_data=f'sub_toggle:{cat.id}')] for cat, en in cats]
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await callback.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer('Обновлено')
