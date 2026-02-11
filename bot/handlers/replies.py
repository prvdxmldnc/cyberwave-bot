from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import desc, select

from bot.keyboards.common import menu_inline_keyboard
from bot.keyboards.pagination import paginated_keyboard
from cyberwave.db import SessionLocal
from cyberwave.models import AccessLevel, AccessRequest, AccessRequestStatus, Category, Post, Reply, User
from cyberwave.services.subscriptions import list_owner_categories, upsert_subscription_category
from cyberwave.services.users import get_or_create_user

router = Router()


class ReplyState(StatesGroup):
    waiting_text = State()
    approve_private_select = State()


def _slice(items: list, page: int, size: int = 10) -> list:
    return items[page * size : (page + 1) * size]


@router.callback_query(F.data.startswith('reply_post:'))
async def reply_start(callback: CallbackQuery, state: FSMContext) -> None:
    post_id = int(callback.data.split(':')[1])
    await state.set_state(ReplyState.waiting_text)
    await state.update_data(reply_post_id=post_id)
    await callback.message.answer('Введите ответ автору:', reply_markup=menu_inline_keyboard())
    await callback.answer()


@router.message(ReplyState.waiting_text)
async def reply_save(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    post_id = (await state.get_data()).get('reply_post_id')
    if not post_id:
        await state.clear()
        await message.answer('Пост не найден.', reply_markup=menu_inline_keyboard())
        return
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        session.add(Reply(post_id=post_id, user_id=user.id, text=message.text or ''))
        await session.commit()
    await state.clear()
    await message.answer('Ответ отправлен ✅', reply_markup=menu_inline_keyboard())


@router.message(F.text == '💬 Входящие')
async def inbox_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='📝 Ответы', callback_data='inbox_replies')],[InlineKeyboardButton(text='🔐 Запросы доступа', callback_data='inbox_requests')],[InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')]])
    await message.answer('Входящие', reply_markup=kb)


@router.callback_query(F.data == 'inbox_replies')
async def inbox_replies(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        rows = await session.execute(
            select(Reply, Post, User)
            .join(Post, Post.id == Reply.post_id)
            .join(User, User.id == Reply.user_id)
            .where(Post.owner_id == owner.id)
            .order_by(desc(Reply.id))
            .limit(100)
        )
    items = rows.all()
    if not items:
        await callback.message.edit_text('Пусто. Ответов нет.', reply_markup=menu_inline_keyboard())
        await callback.answer()
        return
    await state.update_data(reply_items=[(r.id, p.id, u.full_name, r.text) for r, p, u in items], reply_page=0)
    page_items = _slice(items, 0)
    text = '\n'.join(f"{i}) Пост #{p.id} от {u.full_name}: {r.text[:40]}" for i, (r, p, u) in enumerate(page_items, 1))
    kb = paginated_keyboard(0, (len(items)-1)//10 + 1, 'reply_open', 'reply_page', len(page_items), extra_rows=[[InlineKeyboardButton(text='🔐 Запросы доступа', callback_data='inbox_requests')]])
    await callback.message.edit_text(f'Ответы\n\n{text}', reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == 'inbox_requests')
async def inbox_requests(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        rows = await session.execute(
            select(AccessRequest, User)
            .join(User, User.id == AccessRequest.requester_id)
            .where(AccessRequest.owner_id == owner.id, AccessRequest.status == AccessRequestStatus.pending)
            .order_by(desc(AccessRequest.id))
            .limit(100)
        )
    items = rows.all()
    if not items:
        await callback.message.edit_text('Пусто. Запросов нет.', reply_markup=menu_inline_keyboard())
        await callback.answer()
        return
    await state.update_data(req_items=[(req.id, req.requester_id, user.full_name, user.username) for req, user in items], req_page=0)
    page_items = _slice(items, 0)
    text = '\n'.join(f"{i}) @{user.username or '-'} ({user.full_name})" for i, (_, user) in enumerate(page_items, 1))
    kb = paginated_keyboard(0, (len(items)-1)//10 + 1, 'req_open', 'req_page', len(page_items), extra_rows=[[InlineKeyboardButton(text='📝 Ответы', callback_data='inbox_replies')]])
    await callback.message.edit_text(f'Запросы доступа\n\n{text}', reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith('req_page:'))
async def req_page(callback: CallbackQuery, state: FSMContext) -> None:
    page = int(callback.data.split(':')[1])
    items = (await state.get_data()).get('req_items', [])
    page_items = _slice(items, page)
    text = '\n'.join(f"{i}) @{u or '-'} ({name})" for i, (_, _, name, u) in enumerate(page_items, 1))
    kb = paginated_keyboard(page, (len(items)-1)//10 + 1, 'req_open', 'req_page', len(page_items), extra_rows=[[InlineKeyboardButton(text='📝 Ответы', callback_data='inbox_replies')]])
    await state.update_data(req_page=page)
    await callback.message.edit_text(f'Запросы доступа\n\n{text}', reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data.startswith('req_open:'))
async def req_open(callback: CallbackQuery, state: FSMContext) -> None:
    idx = int(callback.data.split(':')[1]) - 1
    data = await state.get_data()
    page_items = _slice(data.get('req_items', []), data.get('req_page', 0))
    if idx < 0 or idx >= len(page_items):
        await callback.answer('Нет такого запроса', show_alert=True)
        return
    req_id, requester_id, name, username = page_items[idx]
    await state.update_data(active_req_id=req_id, active_requester_id=requester_id, private_selected=[])
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text='✅ Выдать доступ', callback_data='req_approve')],[InlineKeyboardButton(text='❌ Отклонить', callback_data='req_reject')],[InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')]])
    await callback.message.edit_text(f'Запрос от @{username or "-"} ({name})', reply_markup=kb)
    await callback.answer()


@router.callback_query(F.data == 'req_reject')
async def req_reject(callback: CallbackQuery, state: FSMContext) -> None:
    req_id = (await state.get_data()).get('active_req_id')
    if not req_id:
        await callback.answer('Запрос не выбран')
        return
    async with SessionLocal() as session:
        req = await session.get(AccessRequest, req_id)
        if req:
            req.status = AccessRequestStatus.rejected
            await session.commit()
    await callback.message.edit_text('Запрос отклонён', reply_markup=menu_inline_keyboard())
    await callback.answer('Готово')


@router.callback_query(F.data == 'req_approve')
async def req_approve(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    await state.set_state(ReplyState.approve_private_select)
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        cats = await list_owner_categories(session, owner.id, [AccessLevel.private])
    rows = [[InlineKeyboardButton(text=f'❌ {c.name}', callback_data=f'priv_toggle:{c.id}')] for c in cats]
    rows.append([InlineKeyboardButton(text='✅ Подтвердить', callback_data='priv_confirm')])
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await state.update_data(private_options=[(c.id, c.name) for c in cats], private_selected=[])
    await callback.message.edit_text('Выберите приватные категории:', reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(ReplyState.approve_private_select, F.data.startswith('priv_toggle:'))
async def priv_toggle(callback: CallbackQuery, state: FSMContext) -> None:
    cat_id = int(callback.data.split(':')[1])
    data = await state.get_data()
    selected = set(data.get('private_selected', []))
    options = data.get('private_options', [])
    if cat_id in selected:
        selected.remove(cat_id)
    else:
        selected.add(cat_id)
    await state.update_data(private_selected=list(selected))
    rows = [[InlineKeyboardButton(text=f"{'✅' if cid in selected else '❌'} {name}", callback_data=f'priv_toggle:{cid}')] for cid, name in options]
    rows.append([InlineKeyboardButton(text='✅ Подтвердить', callback_data='priv_confirm')])
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await callback.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    await callback.answer()


@router.callback_query(ReplyState.approve_private_select, F.data == 'priv_confirm')
async def priv_confirm(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    data = await state.get_data()
    req_id = data.get('active_req_id')
    requester_id = data.get('active_requester_id')
    selected = data.get('private_selected', [])
    if not req_id or not requester_id:
        await callback.answer('Запрос не выбран')
        return
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        req = await session.get(AccessRequest, req_id)
        if not req:
            await callback.answer('Запрос не найден', show_alert=True)
            return
        req.status = AccessRequestStatus.approved
        sub = await session.scalar(select(Subscription).where(Subscription.subscriber_id == requester_id, Subscription.publisher_id == owner.id))
        if sub:
            for cat_id in selected:
                await upsert_subscription_category(session, sub.id, cat_id, True)
        await session.commit()
        subscriber = await session.get(User, requester_id)
        cat_names = [name for cid, name in data.get('private_options', []) if cid in set(selected)]
    await state.clear()
    await callback.message.edit_text('Доступ выдан ✅', reply_markup=menu_inline_keyboard())
    await callback.answer('Готово')
    if subscriber and selected:
        await callback.bot.send_message(subscriber.tg_id, 'Открыт доступ к: ' + ', '.join(cat_names) + '\n⚙️ Настроить подписку')
