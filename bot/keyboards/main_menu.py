from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


MAIN_MENU_TEXT = 'Главное меню'
MAIN_MENU_BUTTONS = {
    '✍️ Написать',
    '⚙️ Доступ',
    '👥 Подписчики',
    '⭐️ Подписки',
    '🗂 Мои посты',
    '💬 Входящие',
    '🏠 Меню',
}


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text='✍️ Написать'), KeyboardButton(text='⚙️ Доступ')],
            [KeyboardButton(text='👥 Подписчики'), KeyboardButton(text='⭐️ Подписки')],
            [KeyboardButton(text='🗂 Мои посты'), KeyboardButton(text='💬 Входящие')],
            [KeyboardButton(text='🏠 Меню')],
        ],
        resize_keyboard=True,
    )
