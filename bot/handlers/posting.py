from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from cyberwave.db import SessionLocal
from cyberwave.services.access import create_category, list_categories
from cyberwave.services.deliveries import create_post_and_deliveries
from cyberwave.services.users import get_or_create_user

router = Router()


class PostingState(StatesGroup):
    waiting_text = State()
    waiting_category = State()


@router.message(F.text == '✍️ Написать')
async def begin_post(message: Message, state: FSMContext) -> None:
    await state.set_state(PostingState.waiting_text)
    await state.update_data(add_category_for_post=False)
    await message.answer('Отправьте текст поста:')


@router.message(PostingState.waiting_text)
async def collect_text(message: Message, state: FSMContext) -> None:
    if not message.from_user:
        return
    data = await state.get_data()
    if data.get('add_category_for_post'):
        async with SessionLocal() as session:
            user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
            category = await create_category(session, user.id, message.text or 'Новая категория')
        await state.clear()
        await message.answer(f'Категория {category.name} создана. Теперь можно отправить пост.')
        return

    await state.update_data(post_text=message.text or '')
    async with SessionLocal() as session:
        user = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        categories = await list_categories(session, user.id)
    rows = [[InlineKeyboardButton(text='Офтоп (всем подписчикам)', callback_data='post_offtopic')]]
    rows += [[InlineKeyboardButton(text=cat.name, callback_data=f'post_cat:{cat.id}')] for cat in categories]
    rows.append([InlineKeyboardButton(text='+ Категория', callback_data='post_add_category')])
    await state.set_state(PostingState.waiting_category)
    await message.answer('Выберите категорию:', reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@router.callback_query(PostingState.waiting_category, F.data == 'post_add_category')
async def post_add_category(callback, state: FSMContext) -> None:  # type: ignore[no-untyped-def]
    await state.set_state(PostingState.waiting_text)
    await state.update_data(add_category_for_post=True)
    await callback.message.answer('Введите название категории (затем снова нажмите ✍️ Написать):')
    await callback.answer()


@router.callback_query(PostingState.waiting_category, F.data.startswith('post_'))
async def publish_post(callback, state: FSMContext) -> None:  # type: ignore[no-untyped-def]
    if not callback.from_user:
        return
    data = await state.get_data()
    text = data.get('post_text', '')
    category_id = None
    is_offtopic = callback.data == 'post_offtopic'
    if callback.data.startswith('post_cat:'):
        category_id = int(callback.data.split(':')[1])

    async with SessionLocal() as session:
        user = await get_or_create_user(session, callback.from_user.id, callback.from_user.username, callback.from_user.full_name)
        await create_post_and_deliveries(session, user.id, text, category_id, is_offtopic)

    await state.clear()
    await callback.message.answer('Пост сохранен и отправлен в очередь рассылки.')
    await callback.answer('Опубликовано')
