import secrets
from functools import lru_cache
from pydantic import Field

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    app_name: str = "AI Study Assistant"
    environment: str = "development"
    database_url: str = "sqlite:///./study_assistant.db"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_daily_limit: int = Field(default=20, ge=1, le=100)
    hybrid_retrieval: bool = True
    jwt_secret: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    access_token_minutes: int = 60
    secure_cookies: bool = False
    upload_dir: str = "data/uploads"
    max_upload_mb: int = 15

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()

