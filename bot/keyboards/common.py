from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def menu_inline_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')]]
    )


def append_menu_button(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[*rows, [InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')]]
    )
