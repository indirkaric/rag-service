import pytest
from pydantic import ValidationError

from app.config import Settings


def test_defaults_point_to_local_database_and_bge_small() -> None:
    settings = Settings()

    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.embedding_model == "BAAI/bge-small-en-v1.5"
    assert settings.embedding_dim == 384


def test_overlap_must_be_below_chunk_size() -> None:
    with pytest.raises(ValidationError):
        Settings(chunk_size_tokens=100, chunk_overlap_tokens=100)


def test_default_database_url_points_to_rag_db_on_5472(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RAG_SERVICE_DATABASE_URL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.database_url == "postgresql+psycopg://rag_app:rag_app@localhost:5472/rag"
