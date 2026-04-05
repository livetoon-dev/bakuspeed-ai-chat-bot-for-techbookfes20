from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "bakuspeed-ai-chat-bot"
    environment: str = Field(default="development", validation_alias="APP_ENV")
    host: str = "0.0.0.0"
    port: int = 8000
    database_url: str = Field(validation_alias="DATABASE_URL")
    openai_api_key: str = Field(
        default="development-key",
        validation_alias=AliasChoices("OPENAI_API_KEY", "CEREBRAS_API_KEY"),
    )
    openai_base_url: str = Field(
        default="https://api.cerebras.ai/v1",
        validation_alias=AliasChoices("OPENAI_BASE_URL", "CEREBRAS_BASE_URL"),
    )
    openai_model: str = Field(
        default="gpt-oss-120b",
        validation_alias=AliasChoices("OPENAI_MODEL", "CEREBRAS_MODEL"),
    )
    openai_temperature: float = Field(
        default=1.0,
        validation_alias=AliasChoices("OPENAI_TEMPERATURE", "CEREBRAS_TEMPERATURE"),
    )
    openai_top_p: float = Field(
        default=1.0,
        validation_alias=AliasChoices("OPENAI_TOP_P", "CEREBRAS_TOP_P"),
    )
    openai_max_tokens: int = Field(
        default=32768,
        validation_alias=AliasChoices("OPENAI_MAX_TOKENS", "CEREBRAS_MAX_TOKENS"),
    )
    openai_reasoning_effort: str = Field(
        default="medium",
        validation_alias=AliasChoices(
            "OPENAI_REASONING_EFFORT", "CEREBRAS_REASONING_EFFORT"
        ),
    )
    system_prompt: str = Field(
        default="",
        validation_alias=AliasChoices("SYSTEM_PROMPT", "OPENAI_SYSTEM_PROMPT"),
    )
    database_ssl_ca: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices("DATABASE_SSL_CA", "TIDB_SSL_CA"),
    )

    @property
    def frontend_dist_dir(self) -> Path:
        return BASE_DIR / "frontend" / "dist"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
