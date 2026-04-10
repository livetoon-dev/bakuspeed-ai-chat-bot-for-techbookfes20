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
    qdrant_url: str = Field(validation_alias="QDRANT_URL")
    qdrant_api_key: Optional[str] = Field(
        default=None, validation_alias="QDRANT_API_KEY"
    )
    qdrant_collection: str = Field(
        default="rag_documents", validation_alias="QDRANT_COLLECTION"
    )
    qdrant_timeout_seconds: float = Field(
        default=10.0, validation_alias="QDRANT_TIMEOUT_SECONDS"
    )
    embedding_model_name: str = Field(
        default="cl-nagoya/ruri-v3-310m", validation_alias="EMBEDDING_MODEL_NAME"
    )
    embedding_model_path: Path = Field(
        default=BASE_DIR / "TorchModel" / "Embedding" / "ruri_v3_sentence_embedding.pt",
        validation_alias="EMBEDDING_MODEL_PATH",
    )
    embedding_tokenizer_path: Path = Field(
        default=BASE_DIR / "TorchModel" / "Embedding" / "tokenizer.json",
        validation_alias="EMBEDDING_TOKENIZER_PATH",
    )
    embedding_device: str = Field(default="cpu", validation_alias="EMBEDDING_DEVICE")
    embedding_batch_size: int = Field(
        default=4, validation_alias="EMBEDDING_BATCH_SIZE"
    )
    embedding_max_seq_length: int = Field(
        default=8192, validation_alias="EMBEDDING_MAX_SEQ_LENGTH"
    )
    hf_home: str = Field(default="/app/.cache/huggingface", validation_alias="HF_HOME")
    rag_similarity_threshold: float = Field(
        default=0.85, validation_alias="RAG_SIMILARITY_THRESHOLD"
    )
    rag_search_limit: int = Field(default=6, validation_alias="RAG_SEARCH_LIMIT")
    rag_max_hints: int = Field(default=4, validation_alias="RAG_MAX_HINTS")
    rag_chunk_soft_limit: int = Field(
        default=1000, validation_alias="RAG_CHUNK_SOFT_LIMIT"
    )
    rag_chunk_hard_limit: int = Field(
        default=1500, validation_alias="RAG_CHUNK_HARD_LIMIT"
    )
    rag_chunk_overlap: int = Field(default=150, validation_alias="RAG_CHUNK_OVERLAP")

    @property
    def frontend_dist_dir(self) -> Path:
        return BASE_DIR / "frontend" / "dist"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
