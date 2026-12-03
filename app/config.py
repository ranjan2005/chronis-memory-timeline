"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings backed by environment variables and optional .env file."""

    app_name: str = "Chronis Mini Privacy-Aware Memory Timeline"
    app_env: str = "development"
    database_url: str = "sqlite:///./chronis.db"
    default_user_id: int = 1
    seed_demo_data: bool = True
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
