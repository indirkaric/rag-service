import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import CollectionExistsError
from app.models import Chunk, Document
from app.repositories.collections import CollectionRepository
from app.repositories.documents import DocumentRepository, NewChunk
from tests.fakes import FakeEmbedder


def test_create_get_and_list(db_session: Session) -> None:
    repo = CollectionRepository(db_session)
    created = repo.create("b-docs", "B", "fake-embedder", 384)
    repo.create("a-docs", None, "fake-embedder", 384)

    found = repo.get_by_name("b-docs")
    items, total = repo.list(0, 1)

    assert found is not None
    assert found.id == created.id
    assert found.created_at is not None
    assert repo.get_by_name("missing") is None
    assert total == 2
    assert [item.name for item in items] == ["a-docs"]


def test_duplicate_name_raises_exists(db_session: Session) -> None:
    repo = CollectionRepository(db_session)
    repo.create("docs", None, "fake-embedder", 384)

    with pytest.raises(CollectionExistsError):
        repo.create("docs", None, "fake-embedder", 384)


def test_delete_cascades_to_documents_and_chunks(db_session: Session) -> None:
    collections = CollectionRepository(db_session)
    collection = collections.create("docs", None, "fake-embedder", 384)
    chunk = NewChunk(0, "Some text.", 3, FakeEmbedder().vector("Some text."))
    DocumentRepository(db_session).save(collection.id, "doc-1", None, {}, "0" * 64, [chunk])

    collections.delete(collection)

    assert db_session.scalar(select(func.count()).select_from(Document)) == 0
    assert db_session.scalar(select(func.count()).select_from(Chunk)) == 0
