from sqlalchemy import Engine, text

from alembic import command
from tests.repositories.conftest import alembic_config

TABLES = {"collections", "documents", "chunks"}
INDEXES = {"ix_chunks_embedding_hnsw", "ix_chunks_content_tsv", "ix_documents_metadata"}


def _tables(engine: Engine) -> set[str]:
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
        )
        return {row[0] for row in rows} & TABLES


def _indexes(engine: Engine) -> dict[str, str]:
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'"))
        return {row[0]: row[1] for row in rows if row[0] in INDEXES}


def test_upgrade_creates_schema_and_downgrade_drops_it(engine: Engine, database_url: str) -> None:
    config = alembic_config(database_url)
    with engine.connect() as connection:
        extension = connection.execute(text("SELECT extname FROM pg_extension WHERE extname = 'vector'")).scalar()

    assert extension == "vector"
    assert _tables(engine) == TABLES
    indexes = _indexes(engine)
    assert set(indexes) == INDEXES
    assert "hnsw" in indexes["ix_chunks_embedding_hnsw"]
    assert "vector_cosine_ops" in indexes["ix_chunks_embedding_hnsw"]
    assert "jsonb_path_ops" in indexes["ix_documents_metadata"]
    assert "gin" in indexes["ix_chunks_content_tsv"]

    command.downgrade(config, "base")
    try:
        assert _tables(engine) == set()
        assert _indexes(engine) == {}
    finally:
        command.upgrade(config, "head")

    assert _tables(engine) == TABLES
