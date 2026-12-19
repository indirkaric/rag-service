from sqlalchemy.orm import Session

from app.config import Settings
from app.repositories.collections import CollectionRepository
from app.repositories.documents import DocumentRepository
from app.repositories.search import SearchRepository
from app.schemas.documents import DocumentUpsert
from app.schemas.search import SearchMode, SearchRequest
from app.services.documents import DocumentService
from app.services.search import NoopReranker, SearchService
from tests.fakes import FakeEmbedder


def _seed(db_session: Session, embedder: FakeEmbedder) -> None:
    """15 notes that share "the" with the query and one rare chunk that only shares "zyxwquark"."""
    collections = CollectionRepository(db_session)
    collections.create("lessons", None, embedder.model_name, embedder.dimension)
    documents = DocumentService(collections, DocumentRepository(db_session), embedder, Settings())
    for i in range(15):
        content = f"# Note {i}\n\nThe service publishes one port and keeps the configuration in the settings {i}."
        documents.upsert("lessons", DocumentUpsert(source=f"note-{i}", content=content, metadata={"service": "a"}))
    rare = "# Liquibase\n\nChangesets follow a zyxwquark rule strictly, always and everywhere."
    documents.upsert("lessons", DocumentUpsert(source="rare", content=rare, metadata={"service": "identity"}))


def _search(db_session: Session, embedder: FakeEmbedder) -> SearchService:
    collections = CollectionRepository(db_session)
    return SearchService(collections, SearchRepository(db_session), embedder, NoopReranker(), Settings())


def test_hybrid_finds_rare_keyword_chunk(db_session: Session) -> None:
    embedder = FakeEmbedder()
    _seed(db_session, embedder)
    service = _search(db_session, embedder)

    vector = service.search("lessons", SearchRequest(query="the zyxwquark", top_k=3, mode=SearchMode.VECTOR))
    hybrid = service.search("lessons", SearchRequest(query="the zyxwquark", top_k=3))

    assert "rare" not in [hit.source for hit in vector.results]
    assert hybrid.results[0].source == "rare"


def test_keyword_mode_matches_full_text(db_session: Session) -> None:
    embedder = FakeEmbedder()
    _seed(db_session, embedder)

    response = _search(db_session, embedder).search(
        "lessons", SearchRequest(query="zyxwquark", mode=SearchMode.KEYWORD)
    )

    assert [hit.source for hit in response.results] == ["rare"]
    assert response.results[0].score > 0


def test_filter_restricts_to_matching_documents(db_session: Session) -> None:
    embedder = FakeEmbedder()
    _seed(db_session, embedder)

    response = _search(db_session, embedder).search(
        "lessons", SearchRequest(query="service port", mode=SearchMode.VECTOR, filter={"service": "identity"})
    )

    assert [hit.source for hit in response.results] == ["rare"]
    assert response.results[0].metadata == {"service": "identity"}
