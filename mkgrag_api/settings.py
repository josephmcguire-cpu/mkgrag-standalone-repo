"""Environment-driven settings for the standalone MKGRAG API.

Loaded from the process environment and optional ``.env`` (see ``Settings.model_config``).
Neo4j Bolt is used by the Python API when ``MKGRAG_BACKEND=neo4j``; the Next.js app uses the
same Bolt settings (``NEO4J_*`` in ``web/``).
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All tunables for ``mkgrag_api`` and repository construction."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    api_cors_origins: str = Field(
        default=(
            "http://localhost:3000,http://127.0.0.1:3000,"
            "http://localhost:3001,http://127.0.0.1:3001,"
            "http://localhost:3002,http://127.0.0.1:3002,"
            "http://localhost:8088"
        ),
        alias="API_CORS_ORIGINS",
        description="Comma-separated origins for CORS middleware.",
    )
    mkgrag_backend: str = Field(
        default="memory",
        alias="MKGRAG_BACKEND",
        description="``memory`` or ``neo4j`` (falls back to memory if Neo4j URI missing).",
    )
    neo4j_uri: str = Field(
        default="",
        alias="NEO4J_URI",
        description="Bolt URI: bolt://neo4j:7687 in Compose, bolt://127.0.0.1:17687 on host (default publish).",
    )
    neo4j_user: str = Field(default="neo4j", alias="NEO4J_USER")
    neo4j_password: str = Field(
        default="",
        alias="NEO4J_PASSWORD",
        description="Neo4j password; set for bundled compose DB.",
    )
    neo4j_database: str = Field(default="neo4j", alias="NEO4J_DATABASE")
    neo4j_bolt_auth_disabled: bool = Field(
        default=False,
        alias="NEO4J_BOLT_AUTH_DISABLED",
        description=(
            "If true, Bolt driver uses no auth (server auth off, e.g. Docker NEO4J_AUTH=none on a fresh volume). "
            "Local dev only; never in production."
        ),
    )

    @field_validator("neo4j_bolt_auth_disabled", mode="before")
    @classmethod
    def _coerce_neo4j_bolt_auth_disabled(cls, v: object) -> bool:
        if isinstance(v, bool):
            return v
        if v is None:
            return False
        s = str(v).strip().lower()
        return s in ("1", "true", "yes", "on")

    mkgrag_default_dataset: str = Field(
        default="small",
        alias="MKGRAG_DEFAULT_DATASET",
        description=(
            "Default dataset for reporting and initial memory auto-seed "
            "(small | medium | large; catalog maps to small for seed)."
        ),
    )
    mkgrag_auto_seed_memory: bool = Field(
        default=True,
        alias="MKGRAG_AUTO_SEED_MEMORY",
        description="Load synthetic corpus on first repo access when backend is memory.",
    )
    mkgrag_auto_seed_neo4j: bool = Field(
        default=True,
        alias="MKGRAG_AUTO_SEED_NEO4J",
        description="Insert minimal demo rows when Neo4j has no chunks for the requested dataset.",
    )
    embedding_model_id: str = Field(
        default="BAAI/bge-small-en-v1.5",
        alias="EMBEDDING_MODEL_ID",
        description="FastEmbed model id for query and chunk vectors.",
    )
    embedding_dim: int = Field(
        default=384,
        alias="EMBEDDING_DIM",
        description="Vector size; must match the embedding model.",
    )
    ollama_base_url: str = Field(
        default="",
        alias="OLLAMA_BASE_URL",
        description="Ollama root URL for LLM answers and health (empty disables).",
    )
    ollama_model: str = Field(default="tinyllama", alias="OLLAMA_MODEL")
    ollama_chat_num_ctx: int = Field(
        default=4096,
        alias="OLLAMA_CHAT_NUM_CTX",
        description="``num_ctx`` passed to Ollama chat completions.",
    )
    whisper_base_url: str = Field(
        default="",
        alias="WHISPER_BASE_URL",
        description="Optional Whisper HTTP service root for health probes.",
    )
    whisper_health_path: str = Field(
        default="/health",
        alias="WHISPER_HEALTH_PATH",
        description="GET path under ``WHISPER_BASE_URL``.",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
