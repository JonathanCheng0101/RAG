from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    redis_url: str = Field(default="redis://redis:6379/0", alias="REDIS_URL")
    database_url: str = Field(
        default="postgresql://rag:rag@postgres:5432/rag",
        alias="DATABASE_URL",
    )
    database_sslmode: str | None = Field(default=None, alias="DATABASE_SSLMODE")
    queue_name: str = Field(default="query-jobs", alias="QUEUE_NAME")
    cache_ttl_seconds: int = Field(default=300, alias="CACHE_TTL_SECONDS")
    worker_poll_seconds: int = Field(default=2, alias="WORKER_POLL_SECONDS")
    document_dir: str = Field(default="data/documents", alias="DOCUMENT_DIR")
    retrieval_top_k: int = Field(default=3, alias="RETRIEVAL_TOP_K")
    min_retrieval_score: float = Field(default=0.05, alias="MIN_RETRIEVAL_SCORE")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-5.4-mini", alias="OPENAI_MODEL")
    openai_embedding_model: str = Field(
        default="text-embedding-3-large",
        alias="OPENAI_EMBEDDING_MODEL",
    )
    openai_max_context_chunks: int = Field(default=4, alias="OPENAI_MAX_CONTEXT_CHUNKS")
    onprem_service_url: str = Field(default="http://onprem:8001", alias="ONPREM_SERVICE_URL")


settings = Settings()
