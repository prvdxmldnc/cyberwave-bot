from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.handlers.categories import access_menu
from bot.handlers.posting import begin_post
from bot.handlers.posts import my_posts_menu
from bot.handlers.replies import inbox_menu
from bot.handlers.start import show_main_menu
from bot.handlers.subscribers import subscribers_list
from bot.handlers.subscriptions import subscriptions_menu
from bot.keyboards.main_menu import MAIN_MENU_BUTTONS, main_menu_keyboard

router = Router()


@router.message(F.text.in_(MAIN_MENU_BUTTONS))
async def global_menu_handler(message: Message, state: FSMContext) -> None:
    await state.clear()
    text = message.text
    if text in {'🏠 Меню'}:
        await show_main_menu(message)
        return
    if text == '✍️ Написать':
        await begin_post(message, state)
    elif text == '⚙️ Доступ':
        await access_menu(message)
    elif text == '👥 Подписчики':
        await subscribers_list(message, state)
    elif text == '⭐️ Подписки':
        await subscriptions_menu(message, state)
    elif text == '🗂 Мои посты':
        await my_posts_menu(message, state)
    elif text == '💬 Входящие':
        await inbox_menu(message)


@router.callback_query(F.data == 'go_menu')
async def global_menu_callback(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    if callback.message:
        await callback.message.answer('Главное меню', reply_markup=main_menu_keyboard())
    await callback.answer()
