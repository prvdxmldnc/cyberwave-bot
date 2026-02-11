from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from bot.keyboards.common import menu_inline_keyboard
from cyberwave.db import SessionLocal
from cyberwave.services.access import create_category, list_categories
from cyberwave.services.deliveries import create_post_and_deliveries
from cyberwave.services.posting_logic import should_autopost_after_category_create
from cyberwave.services.users import get_or_create_user

router = Router()


class PostingState(StatesGroup):
    waiting_text = State()
    waiting_category = State()
    waiting_new_category_name = State()


@router.message(F.text == '✍️ Написать')
async def begin_post(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(PostingState.waiting_text)
    await message.answer('Отправьте текст поста:', reply_markup=menu_inline_keyboard())


@router.message(PostingState.waiting_text)
async def collect_text(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    await state.update_data(draft_post_text=message.text or '')
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        categories = await list_categories(session, user.id)

    rows = [[InlineKeyboardButton(text='Офтоп (всем подписчикам)', callback_data='post_offtopic')]]
    rows += [[InlineKeyboardButton(text=cat.name, callback_data=f'post_cat:{cat.id}')] for cat in categories]
    rows.append([InlineKeyboardButton(text='+ Категория', callback_data='post_add_category')])
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    await state.set_state(PostingState.waiting_category)
    await message.answer('Выберите категорию:', reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(PostingState.waiting_category, F.data == 'post_add_category')
async def post_add_category(callback: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(PostingState.waiting_new_category_name)
    await callback.message.answer('Введите название категории:', reply_markup=menu_inline_keyboard())
    await callback.answer()


@router.message(PostingState.waiting_new_category_name)
async def create_category_for_post(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    draft_text = data.get('draft_post_text')

    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        category = await create_category(session, user.id, message.text or 'Новая категория')
        if should_autopost_after_category_create(draft_text):
            await create_post_and_deliveries(
                session,
                user.id,
                draft_text,
                category.id,
                is_offtopic=False,
            )
            await state.clear()
            await message.answer('Отправлено ✅', reply_markup=menu_inline_keyboard())
            return

    await state.clear()
    await message.answer(f'Категория {category.name} создана.', reply_markup=menu_inline_keyboard())


@router.callback_query(PostingState.waiting_category, F.data.startswith('post_'))
async def publish_post(callback: CallbackQuery, state: FSMContext) -> None:
    if not callback.from_user:
        return
    data = await state.get_data()
    text = data.get('draft_post_text', '')
    category_id = None
    is_offtopic = callback.data == 'post_offtopic'
    if callback.data.startswith('post_cat:'):
        category_id = int(callback.data.split(':')[1])

    async with SessionLocal() as session:
        user = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        await create_post_and_deliveries(session, user.id, text, category_id, is_offtopic)

    await state.clear()
    await callback.message.answer('Пост сохранен и отправлен в очередь рассылки.', reply_markup=menu_inline_keyboard())
    await callback.answer('Опубликовано')
