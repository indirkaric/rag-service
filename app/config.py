"""Settings from the environment (prefix RAG_SERVICE_), with local defaults."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RAG_SERVICE_", env_file=".env", extra="ignore")

    service_name: str = "rag-service"
    api_prefix: str = "/rag-service"
    port: int = 50005


@lru_cache
def get_settings() -> Settings:
    return Settings()
