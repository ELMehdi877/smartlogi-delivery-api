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
    DEBUG: bool = False

    DATABASE_URL: str

    JWT_SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, gt=0)
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:8000"

    FIRST_ADMIN_EMAIL: str | None = None
    FIRST_ADMIN_PASSWORD: str | None = None

    CHATBOT_API_URL: str | None = None
    CHATBOT_API_KEY: str | None = None
    CHATBOT_MODEL: str | None = None
    CHATBOT_TIMEOUT_SECONDS: float = Field(default=60.0, gt=0)

    @property
    def cors_origins_list(self) -> list[str]:
        """Retourne la liste nettoyée des origines CORS autorisées."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance unique de la configuration."""
    return Settings()


settings = get_settings()
