import os
from dataclasses import dataclass


@dataclass(slots=True)
class Settings:
    bot_token: str = os.getenv('BOT_TOKEN', '')
    bot_username: str = os.getenv('BOT_USERNAME', '')
    database_url: str = os.getenv(
        'DATABASE_URL',
        'postgresql+asyncpg://postgres:postgres@db:5432/cyberwave',
    )
    public_base_url: str = os.getenv('PUBLIC_BASE_URL', '')
    session_secret: str = os.getenv('SESSION_SECRET', 'change-me')
    postgres_db: str = os.getenv('POSTGRES_DB', 'cyberwave')
    postgres_user: str = os.getenv('POSTGRES_USER', 'postgres')
    postgres_password: str = os.getenv('POSTGRES_PASSWORD', 'postgres')


settings = Settings()
