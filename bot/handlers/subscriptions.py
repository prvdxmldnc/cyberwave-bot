from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from bot.keyboards.common import menu_inline_keyboard
from bot.keyboards.subscriptions import categories_toggle_keyboard, subscribe_button
from cyberwave.config import settings
from cyberwave.db import SessionLocal
from cyberwave.models import Subscription
from cyberwave.services.subscriptions import (
    get_category_by_token,
    get_or_create_subscription,
    get_subscription_with_owner,
    get_user_by_profile_token,
    list_categories_for_subscription,
    list_subscribable_categories,
    list_subscriptions_for_user,
    upsert_subscription_category,
)
from cyberwave.services.users import get_or_create_user
from cyberwave.services.web_auth import attach_nonce_to_user

router = Router()


class SubState(StatesGroup):
    choose_subscription_number = State()


async def handle_start_profile(message: Message, token: str) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        publisher = await get_user_by_profile_token(session, token)
    if not publisher or publisher.id == user.id:
        await message.answer('Профиль не найден', reply_markup=menu_inline_keyboard())
        return
    await message.answer(f'Профиль автора: {publisher.full_name}', reply_markup=subscribe_button(f'sub_profile:{token}'))


async def handle_start_category(message: Message, token: str) -> None:
    async with SessionLocal() as session:
        category = await get_category_by_token(session, token)
    if not category:
        await message.answer('Категория не найдена', reply_markup=menu_inline_keyboard())
        return
    await message.answer(
        f'Подписаться на автора в категорию {category.name}',
        reply_markup=subscribe_button(f'sub_category:{token}'),
    )


async def handle_start_web(message: Message, nonce: str) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        await attach_nonce_to_user(session, nonce, user.id)
    if settings.public_base_url:
        url = f"{settings.public_base_url.rstrip('/')}/auth/complete?nonce={nonce}"
    else:
        url = f"/auth/complete?nonce={nonce}"
    await message.answer(f'Открыть сайт: {url}', reply_markup=menu_inline_keyboard())


@router.callback_query(F.data.startswith('sub_profile:'))
async def subscribe_from_profile(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    token = callback.data.split(':', 1)[1]
    async with SessionLocal() as session:
        subscriber = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        publisher = await get_user_by_profile_token(session, token)
        if not publisher:
            await callback.answer('Автор не найден', show_alert=True)
            return
        sub = await get_or_create_subscription(session, subscriber.id, publisher.id)
        categories = await list_subscribable_categories(session, publisher.id)
        for category in categories:
            await upsert_subscription_category(session, sub.id, category.id, True)

    await callback.message.answer('Подписка активна. Категории подключены.', reply_markup=menu_inline_keyboard())
    await callback.answer('Готово')


@router.callback_query(F.data.startswith('sub_category:'))
async def subscribe_from_category(callback: CallbackQuery) -> None:
    if not callback.from_user:
        return
    token = callback.data.split(':', 1)[1]
    async with SessionLocal() as session:
        subscriber = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        category = await get_category_by_token(session, token)
        if not category:
            await callback.answer('Категория не найдена', show_alert=True)
            return
        sub = await get_or_create_subscription(session, subscriber.id, category.owner_id)
        await upsert_subscription_category(session, sub.id, category.id, True)

    await callback.message.answer('Подписка включена для выбранной категории.', reply_markup=menu_inline_keyboard())
    await callback.answer('Готово')


@router.message(F.text == '⭐️ Подписки')
async def subscriptions_menu(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        subscriptions = await list_subscriptions_for_user(session, user.id)
        lines = []
        for idx, sub in enumerate(subscriptions, 1):
            owner = await session.get(type(user), sub.publisher_id)
            lines.append(f'{idx}) {owner.full_name if owner else sub.publisher_id}')
    await state.set_state(SubState.choose_subscription_number)
    await message.answer('Ваши подписки:\n' + ('\n'.join(lines) if lines else 'пусто') + '\n\nВведите номер', reply_markup=menu_inline_keyboard())


@router.message(SubState.choose_subscription_number)
async def choose_subscription(message: Message, state: FSMContext) -> None:
    if not message.from_user or not message.text or not message.text.isdigit():
        await message.answer('Введите номер цифрой', reply_markup=menu_inline_keyboard())
        return
    idx = int(message.text)
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        payload = await get_subscription_with_owner(session, user.id, idx)
        if not payload:
            await message.answer('Не найдено', reply_markup=menu_inline_keyboard())
            return
        sub, owner = payload
        categories = await list_categories_for_subscription(session, sub)

    await state.update_data(subscription_id=sub.id)
    buttons = [(cat.id, cat.name, enabled) for cat, enabled in categories]
    await message.answer(
        f'Управление подпиской на {owner.full_name}',
        reply_markup=categories_toggle_keyboard(buttons, done_callback='sub_done', toggle_prefix='sub_toggle'),
    )


@router.callback_query(F.data.startswith('sub_toggle:'))
async def toggle_category(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    cat_id = int(callback.data.split(':')[1])
    data = await state.get_data()
    sub_id = data.get('subscription_id')
    if not sub_id:
        await callback.answer('Сначала выберите подписку')
        return

    async with SessionLocal() as session:
        sub = await session.get(Subscription, sub_id)
        if not sub:
            await callback.answer('Подписка не найдена', show_alert=True)
            return
        categories = await list_categories_for_subscription(session, sub)
        current = next((enabled for cat, enabled in categories if cat.id == cat_id), False)
        await upsert_subscription_category(session, sub.id, cat_id, not current)
        categories = await list_categories_for_subscription(session, sub)

    buttons = [(cat.id, cat.name, enabled) for cat, enabled in categories]
    await callback.message.edit_reply_markup(
        reply_markup=categories_toggle_keyboard(buttons, done_callback='sub_done', toggle_prefix='sub_toggle')
    )
    await callback.answer('Обновлено')


@router.callback_query(F.data == 'sub_done')
async def sub_done(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer('Сохранено')
    await callback.message.answer('Готово', reply_markup=menu_inline_keyboard())
