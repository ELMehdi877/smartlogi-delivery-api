from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration globale chargée depuis le fichier .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SmartLogi Delivery API"
    APP_ENV: str = "development"
    DEBUG: bool = True

    DATABASE_URL: str

    CHATBOT_API_URL: str | None = None
    CHATBOT_API_KEY: str | None = None
    CHATBOT_MODEL: str | None = None
    CHATBOT_TIMEOUT_SECONDS: float = Field(default=60.0, gt=0)


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance unique de la configuration."""
    return Settings()


settings = get_settings()
