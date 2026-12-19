"""Settings from the environment (prefix RAG_SERVICE_), with local defaults."""

from functools import lru_cache
from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAG_SERVICE_", env_file=".env", extra="ignore")

    service_name: str = "rag-service"
    api_prefix: str = "/rag-service"
    port: int = 50005

    database_url: str = "postgresql+psycopg://rag_app:rag_app@localhost:5472/rag"

    embedder: Literal["fastembed"] = "fastembed"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    embedding_cache_dir: str | None = None
    embedding_batch_size: int = 32

    chunk_size_tokens: int = 512
    chunk_overlap_tokens: int = 77
    rrf_k: int = 60

    @model_validator(mode="after")
    def _overlap_below_size(self) -> Self:
        if self.chunk_overlap_tokens >= self.chunk_size_tokens:
            raise ValueError("chunk_overlap_tokens must be smaller than chunk_size_tokens")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
