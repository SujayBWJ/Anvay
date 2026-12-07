import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    DB_PATH: str = "./anvay.db"
    STORAGE_DIR: str = "./storage"
    SESSION_SECRET: str = ""
    ENVIRONMENT: Literal["development", "production", "test"] = "development"
    COLLEGE_EMAIL_DOMAIN: str = ""
    LLM_PROVIDER: str = "anthropic"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""
    LLM_DAILY_LIMIT: int = 20
    DEMO_PASSWORD: str = ""
    ENABLE_F4: bool = False
    ENABLE_F5: bool = False
    ENABLE_F7: bool = False
    RETENTION_DAYS: int = 30

    @model_validator(mode="after")
    def generate_session_secret(self) -> "Settings":
        if not self.SESSION_SECRET:
            self.SESSION_SECRET = secrets.token_urlsafe(32)
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
