from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.keyboards.common import append_menu_button
from cyberwave.config import settings
from cyberwave.models import AccessLevel, Category
from cyberwave.services.links import category_bot_link


def categories_keyboard(categories: list[Category]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=cat.name, callback_data=f'cat_open:{cat.id}')]
        for cat in categories
    ]
    rows.append([InlineKeyboardButton(text='+ Категория', callback_data='cat_add')])
    return append_menu_button(rows)


def category_manage_keyboard(category: Category) -> InlineKeyboardMarkup:
    level_map = {
        AccessLevel.subscribers: '👥 Подписчикам',
        AccessLevel.private: '🔒 Только мне',
        AccessLevel.link: '🔗 Только по ссылке',
    }
    link = category_bot_link(settings.bot_username, category.token)
    return append_menu_button(
        [
            [InlineKeyboardButton(text='Переименовать', callback_data=f'cat_rename:{category.id}')],
            [InlineKeyboardButton(text='Удалить', callback_data=f'cat_delete:{category.id}')],
            [
                InlineKeyboardButton(
                    text=f"Доступ: {level_map[category.access_level]}",
                    callback_data=f'cat_access:{category.id}',
                )
            ],
            [InlineKeyboardButton(text='Ссылка на категорию', url=link)],
            [InlineKeyboardButton(text='Назад', callback_data='cat_back')],
        ]
    )
