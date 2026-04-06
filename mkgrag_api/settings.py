"""Environment-driven settings (subset of former mam_common.Settings for MKGRAG)."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    api_cors_origins: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000,http://localhost:8088",
        alias="API_CORS_ORIGINS",
    )
    mkgrag_backend: str = Field(default="memory", alias="MKGRAG_BACKEND")
    arcadedb_http_url: str = Field(default="", alias="ARCADEDB_HTTP_URL")
    arcadedb_user: str = Field(default="root", alias="ARCADEDB_USER")
    arcadedb_password: str = Field(default="", alias="ARCADEDB_PASSWORD")
    arcadedb_database: str = Field(default="mkgrag", alias="ARCADEDB_DATABASE")
    mkgrag_default_dataset: str = Field(default="small", alias="MKGRAG_DEFAULT_DATASET")
    mkgrag_auto_seed_memory: bool = Field(default=True, alias="MKGRAG_AUTO_SEED_MEMORY")
    mkgrag_auto_seed_arcade: bool = Field(default=True, alias="MKGRAG_AUTO_SEED_ARCADE")
    embedding_model_id: str = Field(default="BAAI/bge-small-en-v1.5", alias="EMBEDDING_MODEL_ID")
    embedding_dim: int = Field(default=384, alias="EMBEDDING_DIM")
    ollama_base_url: str = Field(default="", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="tinyllama", alias="OLLAMA_MODEL")
    ollama_chat_num_ctx: int = Field(default=4096, alias="OLLAMA_CHAT_NUM_CTX")

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
