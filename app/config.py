from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    bot_token: str
    admin_login: str = "admin"
    admin_password: str = "change_this_password"
    database_url: str

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Railway PostgreSQL URL'ini SQLAlchemy asyncpg formatiga o'tkazadi."""
        url = str(value).strip()
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url


BASE_DIR = Path(__file__).resolve().parent.parent
(BASE_DIR / "exports").mkdir(parents=True, exist_ok=True)
settings = Settings()
