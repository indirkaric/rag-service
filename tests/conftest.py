import pytest
from fastapi.testclient import TestClient

from app.api.collections import get_collection_service
from app.api.documents import get_document_service
from app.api.search import get_search_service
from app.config import Settings
from app.main import create_app
from app.services.collections import CollectionService
from app.services.documents import DocumentService
from app.services.search import NoopReranker, SearchService
from tests.fakes import FakeCollectionRepository, FakeDocumentRepository, FakeEmbedder, FakeSearchRepository


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def settings() -> Settings:
    return Settings()


@pytest.fixture
def collections_repo() -> FakeCollectionRepository:
    return FakeCollectionRepository()


@pytest.fixture
def documents_repo() -> FakeDocumentRepository:
    return FakeDocumentRepository()


@pytest.fixture
def search_repo(documents_repo: FakeDocumentRepository) -> FakeSearchRepository:
    return FakeSearchRepository(documents_repo)


@pytest.fixture
def client(
    embedder: FakeEmbedder,
    settings: Settings,
    collections_repo: FakeCollectionRepository,
    documents_repo: FakeDocumentRepository,
    search_repo: FakeSearchRepository,
) -> TestClient:
    """The app with every service wired to the fakes: no database, no model."""
    app = create_app()
    app.dependency_overrides[get_collection_service] = lambda: CollectionService(collections_repo, embedder)
    app.dependency_overrides[get_document_service] = lambda: DocumentService(
        collections_repo, documents_repo, embedder, settings
    )
    app.dependency_overrides[get_search_service] = lambda: SearchService(
        collections_repo, search_repo, embedder, NoopReranker(), settings
    )
    return TestClient(app)
