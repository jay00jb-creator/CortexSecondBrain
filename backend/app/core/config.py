from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://cortex:cortex@localhost:5432/cortex"
    redis_url: str = "redis://localhost:6379/0"

    s3_endpoint: str = "http://localhost:9000"
    s3_bucket: str = "cortex"
    s3_access_key: str = "cortex-minio"
    s3_secret_key: str = "cortex-minio-secret"
    s3_region: str = "us-east-1"

    auth_secret: str = "dev-only-secret-change-me"
    access_token_expire_minutes: int = 1440

    environment: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"

    max_upload_mb: int = 100
    rate_limit_per_minute: int = 240
    rate_limit_ingest_per_minute: int = 30

    # --- AI providers (Phase 2) ---
    ollama_base_url: str = "http://host.docker.internal:11434"
    anthropic_api_key: str | None = None
    openrouter_api_key: str | None = None
    openai_api_key: str | None = None
    voyage_api_key: str | None = None
    # One 3B model for every role keeps a single model resident in RAM
    model_chat: str = "ollama:qwen2.5:3b"
    model_enrichment: str = "ollama:qwen2.5:3b"
    model_fast: str = "ollama:qwen2.5:3b"
    embedding_model: str = "ollama:nomic-embed-text"
    embedding_dim: int = 768
    whisper_model: str = "base"  # faster-whisper size: tiny|base|small
    # --- RAG tuning ---
    chunk_target_chars: int = 1800
    chunk_overlap_chars: int = 200
    search_candidates: int = 50
    rag_context_chunks: int = 8
    rrf_k: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
