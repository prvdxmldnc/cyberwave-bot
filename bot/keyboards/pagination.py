from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def paginated_keyboard(
    page: int,
    total_pages: int,
    open_prefix: str,
    page_prefix: str,
    count_on_page: int,
    extra_rows: list[list[InlineKeyboardButton]] | None = None,
) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for idx in range(1, count_on_page + 1):
        rows.append([InlineKeyboardButton(text=f'Открыть #{idx}', callback_data=f'{open_prefix}:{idx}')])

    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton(text='⬅️ Новее', callback_data=f'{page_prefix}:{page-1}'))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text='Старее ➡️', callback_data=f'{page_prefix}:{page+1}'))
    if nav:
        rows.append(nav)
    if extra_rows:
        rows.extend(extra_rows)
    rows.append([InlineKeyboardButton(text='🏠 Меню', callback_data='go_menu')])
    return InlineKeyboardMarkup(inline_keyboard=rows)
