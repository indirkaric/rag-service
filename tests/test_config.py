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
