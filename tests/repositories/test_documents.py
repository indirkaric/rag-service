from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chunk
from app.repositories.collections import CollectionRepository
from app.repositories.documents import DocumentRepository, NewChunk
from tests.fakes import FakeEmbedder


def _chunk(ordinal: int, content: str) -> NewChunk:
    return NewChunk(ordinal, content, 2, FakeEmbedder().vector(content))


def test_save_inserts_then_updates_and_replaces_chunks(db_session: Session) -> None:
    collection = CollectionRepository(db_session).create("docs", None, "fake-embedder", 384)
    repo = DocumentRepository(db_session)

    document, created = repo.save(collection.id, "doc-1", "Title", {"kind": "lesson"}, "a" * 64, [_chunk(0, "one")])
    updated, created_again = repo.save(
        collection.id, "doc-1", "New", {"kind": "retro"}, "b" * 64, [_chunk(0, "two"), _chunk(1, "three")]
    )

    assert created is True
    assert created_again is False
    assert updated.id == document.id
    assert updated.title == "New"
    assert updated.metadata_ == {"kind": "retro"}
    assert repo.chunk_count(document.id) == 2
    contents = db_session.scalars(select(Chunk.content).where(Chunk.document_id == document.id).order_by(Chunk.ordinal))
    assert list(contents) == ["two", "three"]


def test_save_without_chunks_keeps_existing_chunks(db_session: Session) -> None:
    collection = CollectionRepository(db_session).create("docs", None, "fake-embedder", 384)
    repo = DocumentRepository(db_session)
    document, _ = repo.save(collection.id, "doc-1", None, {}, "a" * 64, [_chunk(0, "one")])

    repo.save(collection.id, "doc-1", "Title", {"kind": "lesson"}, "a" * 64, None)

    found = repo.get_by_source(collection.id, "doc-1")
    assert found is not None
    assert found.title == "Title"
    assert repo.chunk_count(document.id) == 1
