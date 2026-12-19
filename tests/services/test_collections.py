import pytest

from app.errors import CollectionExistsError, CollectionNotFoundError, EmbedderMismatchError
from app.schemas.collections import CollectionCreate
from app.services.collections import CollectionService
from tests.fakes import FakeCollectionRepository, FakeEmbedder


@pytest.fixture
def service(collections_repo: FakeCollectionRepository, embedder: FakeEmbedder) -> CollectionService:
    return CollectionService(collections_repo, embedder)


def test_create_records_embedder_model_and_dim(service: CollectionService) -> None:
    created = service.create(CollectionCreate(name="factory-lessons", description="Lessons"))

    assert created.name == "factory-lessons"
    assert created.description == "Lessons"
    assert created.embedding_model == "fake-embedder"
    assert created.embedding_dim == 384


def test_create_with_wrong_dimension_raises_mismatch(collections_repo: FakeCollectionRepository) -> None:
    service = CollectionService(collections_repo, FakeEmbedder(dimension=768))

    with pytest.raises(EmbedderMismatchError):
        service.create(CollectionCreate(name="factory-lessons"))
    assert collections_repo.collections == {}


def test_duplicate_raises_exists(service: CollectionService) -> None:
    service.create(CollectionCreate(name="factory-lessons"))

    with pytest.raises(CollectionExistsError):
        service.create(CollectionCreate(name="factory-lessons"))


def test_list_pages_by_name(service: CollectionService) -> None:
    for name in ("c", "a", "b"):
        service.create(CollectionCreate(name=name))

    page = service.list(page=1, size=2)

    assert [item.name for item in page.items] == ["c"]
    assert (page.total, page.page, page.size) == (3, 1, 2)


def test_get_and_delete(service: CollectionService, collections_repo: FakeCollectionRepository) -> None:
    service.create(CollectionCreate(name="docs"))

    assert service.get("docs").name == "docs"
    service.delete("docs")
    assert collections_repo.collections == {}


def test_get_and_delete_unknown_raise_not_found(service: CollectionService) -> None:
    with pytest.raises(CollectionNotFoundError):
        service.get("missing")
    with pytest.raises(CollectionNotFoundError):
        service.delete("missing")
    with pytest.raises(CollectionNotFoundError):
        service.require("missing")
