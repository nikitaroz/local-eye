from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../../.env", ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    environment: str = Field(default="development", alias="APP_ENV")
    database_url: str = Field(
        default="postgresql+asyncpg://local_eye:local_eye@localhost:5432/local_eye",
        alias="DATABASE_URL",
    )
    admin_token: str = Field(default="dev-admin-token", alias="ADMIN_TOKEN")
    legistar_base_url: str = Field(
        default="https://webapi.legistar.com/v1/austintexas",
        alias="LEGISTAR_BASE_URL",
    )
    openai_generation_model: str = Field(default="gpt-5.4-mini", alias="OPENAI_GENERATION_MODEL")
    openai_embedding_model: str = Field(
        default="text-embedding-3-small", alias="OPENAI_EMBEDDING_MODEL"
    )
    ai_provider: str = Field(default="ollama", alias="AI_PROVIDER")
    ask_ai_provider: str | None = Field(default=None, alias="ASK_AI_PROVIDER")
    ollama_base_url: str = Field(default="http://127.0.0.1:11434", alias="OLLAMA_BASE_URL")
    ollama_generation_model: str = Field(default="qwen2.5:7b", alias="OLLAMA_GENERATION_MODEL")
    ollama_digest_model: str | None = Field(default=None, alias="OLLAMA_DIGEST_MODEL")
    ollama_ask_model: str | None = Field(default=None, alias="OLLAMA_ASK_MODEL")
    ask_context_chunks: int = Field(default=3, ge=3, le=12, alias="ASK_CONTEXT_CHUNKS")
    ask_llm_timeout_seconds: float = Field(default=10.0, alias="ASK_LLM_TIMEOUT_SECONDS")
    llm_timeout_seconds: float = Field(default=45.0, alias="LLM_TIMEOUT_SECONDS")
    digest_timeout_seconds: float = Field(default=30.0, alias="DIGEST_TIMEOUT_SECONDS")
    digest_cache_ttl_seconds: float = Field(default=900.0, alias="DIGEST_CACHE_TTL_SECONDS")
    cors_allowed_origins: str = Field(
        default="http://127.0.0.1:3000,http://localhost:3000",
        alias="CORS_ALLOWED_ORIGINS",
    )
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
