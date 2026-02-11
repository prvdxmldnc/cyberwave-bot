from aiogram.types import KeyboardButton, ReplyKeyboardMarkup


MAIN_MENU_TEXT = 'Главное меню'


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text='✍️ Написать'), KeyboardButton(text='⚙️ Доступ')],
            [KeyboardButton(text='👥 Подписчики'), KeyboardButton(text='⭐️ Подписки')],
        ],
        resize_keyboard=True,
    )
