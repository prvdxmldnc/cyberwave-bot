from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def subscribe_button(callback_data: str = 'sub_confirm') -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text='Подписаться', callback_data=callback_data)]]
    )


def categories_toggle_keyboard(
    items: list[tuple[int, str, bool]],
    done_callback: str,
    block_callback: str | None = None,
    toggle_prefix: str = "toggle_cat",
) -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton(
                text=f"{'✅' if enabled else '☐'} {name}",
                callback_data=f'{toggle_prefix}:{cat_id}',
            )
        ]
        for cat_id, name, enabled in items
    ]
    if block_callback:
        rows.append([InlineKeyboardButton(text='Заблокировать / Разблокировать', callback_data=block_callback)])
    rows.append([InlineKeyboardButton(text='Готово', callback_data=done_callback)])
    return InlineKeyboardMarkup(inline_keyboard=rows)
