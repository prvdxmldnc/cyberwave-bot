from cyberwave.config import settings


def profile_bot_link(bot_username: str, profile_token: str) -> str:
    return f'https://t.me/{bot_username}?start=u_{profile_token}'


def profile_web_link(profile_token: str) -> str | None:
    if not settings.public_base_url:
        return None
    return f"{settings.public_base_url.rstrip('/')}/u/{profile_token}"


def category_bot_link(bot_username: str, category_token: str) -> str:
    return f'https://t.me/{bot_username}?start=c_{category_token}'
