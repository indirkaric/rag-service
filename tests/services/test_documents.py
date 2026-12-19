import pytest

from app.config import Settings
from app.errors import CollectionNotFoundError, EmbedderMismatchError
from app.schemas.documents import DocumentUpsert
from app.services.documents import DocumentService
from tests.fakes import FakeCollectionRepository, FakeDocumentRepository, FakeEmbedder

CONTENT = "# Liquibase\n\nNever edit an existing changeset; add a new one. The zyxwquark rule."


@pytest.fixture
def collection(collections_repo: FakeCollectionRepository, embedder: FakeEmbedder):
    return collections_repo.create("factory-lessons", None, embedder.model_name, embedder.dimension)


@pytest.fixture
def service(
    collections_repo: FakeCollectionRepository,
    documents_repo: FakeDocumentRepository,
    embedder: FakeEmbedder,
    settings: Settings,
    collection,
) -> DocumentService:
    return DocumentService(collections_repo, documents_repo, embedder, settings)


def _upsert(content: str = CONTENT, title: str | None = "Liquibase", metadata: dict | None = None) -> DocumentUpsert:
    return DocumentUpsert(source="lesson-001", title=title, content=content, metadata=metadata or {"kind": "lesson"})


def test_new_document_is_created_with_chunks(
    service: DocumentService, documents_repo: FakeDocumentRepository, embedder: FakeEmbedder
) -> None:
    result = service.upsert("factory-lessons", _upsert())

    assert result.status == "created"
    assert result.source == "lesson-001"
    assert result.chunk_count == 1
    chunk = documents_repo.chunks[result.id][0]
    assert chunk.content.startswith("Liquibase\n\n")
    assert len(chunk.embedding) == 384
    assert embedder.calls == 1


def test_same_content_is_unchanged_and_embedder_not_called(
    service: DocumentService, documents_repo: FakeDocumentRepository, embedder: FakeEmbedder
) -> None:
    first = service.upsert("factory-lessons", _upsert())
    calls = embedder.calls

    # Same text with Windows line endings and trailing spaces normalizes to the same hash.
    second = service.upsert("factory-lessons", _upsert(content=CONTENT.replace("\n", "  \r\n")))

    assert second.status == "unchanged"
    assert second.id == first.id
    assert second.chunk_count == 1
    assert embedder.calls == calls
    assert len(documents_repo.saves) == 1


def test_changed_content_is_updated_and_chunks_replaced(
    service: DocumentService, documents_repo: FakeDocumentRepository
) -> None:
    first = service.upsert("factory-lessons", _upsert())

    second = service.upsert("factory-lessons", _upsert(content="# Liquibase\n\nChangesets are append-only."))

    assert second.status == "updated"
    assert second.id == first.id
    assert [chunk.content for chunk in documents_repo.chunks[first.id]] == ["Liquibase\n\nChangesets are append-only."]


def test_metadata_only_change_is_updated_without_embedding(
    service: DocumentService, documents_repo: FakeDocumentRepository, embedder: FakeEmbedder, collection
) -> None:
    first = service.upsert("factory-lessons", _upsert())
    calls = embedder.calls

    second = service.upsert("factory-lessons", _upsert(metadata={"kind": "convention"}))

    assert second.status == "updated"
    assert second.chunk_count == 1
    assert embedder.calls == calls
    assert documents_repo.saves[-1] is None
    assert documents_repo.documents[(collection.id, "lesson-001")].metadata_ == {"kind": "convention"}
    assert first.id == second.id


def test_embeds_in_batches_of_batch_size(
    collections_repo: FakeCollectionRepository,
    documents_repo: FakeDocumentRepository,
    embedder: FakeEmbedder,
    collection,
) -> None:
    settings = Settings(embedding_batch_size=2, chunk_size_tokens=20, chunk_overlap_tokens=0)
    service = DocumentService(collections_repo, documents_repo, embedder, settings)
    content = "\n\n".join(f"# Section {i}\n\nBody of section {i}." for i in range(5))

    result = service.upsert("factory-lessons", _upsert(content=content))

    assert result.chunk_count == 5
    assert embedder.batches == [2, 2, 1]
    assert [chunk.ordinal for chunk in documents_repo.chunks[result.id]] == [0, 1, 2, 3, 4]


def test_unknown_collection_raises_not_found(service: DocumentService) -> None:
    with pytest.raises(CollectionNotFoundError):
        service.upsert("missing", _upsert())


def test_embedder_mismatch_raises(
    collections_repo: FakeCollectionRepository, documents_repo: FakeDocumentRepository, settings: Settings, collection
) -> None:
    service = DocumentService(collections_repo, documents_repo, FakeEmbedder(model_name="other-model"), settings)

    with pytest.raises(EmbedderMismatchError):
        service.upsert("factory-lessons", _upsert())
