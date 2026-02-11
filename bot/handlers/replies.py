from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy import desc, select

from bot.keyboards.common import menu_inline_keyboard
from cyberwave.db import SessionLocal
from cyberwave.models import Post, Reply, User
from cyberwave.services.users import get_or_create_user

router = Router()


class ReplyState(StatesGroup):
    waiting_text = State()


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
    data = await state.get_data()
    post_id = data.get('reply_post_id')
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
async def inbox_menu(message: Message) -> None:
    if not message.from_user:
        return
    async with SessionLocal() as session:
        owner = await get_or_create_user(session, message.from_user.id, message.from_user.username, message.from_user.full_name)
        rows = await session.execute(
            select(Reply, Post, User)
            .join(Post, Post.id == Reply.post_id)
            .join(User, User.id == Reply.user_id)
            .where(Post.owner_id == owner.id)
            .order_by(desc(Reply.id))
            .limit(20)
        )
    items = rows.all()
    if not items:
        await message.answer('Входящих ответов нет.', reply_markup=menu_inline_keyboard())
        return
    text = '\n\n'.join(
        f'Пост #{post.id} от {user.full_name}:\n{reply.text}' for reply, post, user in items
    )
    await message.answer(text, reply_markup=menu_inline_keyboard())
