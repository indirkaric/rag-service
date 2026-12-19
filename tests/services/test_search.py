import uuid

import pytest

from app.config import Settings
from app.errors import CollectionNotFoundError, EmbedderMismatchError
from app.repositories.search import ChunkHit
from app.schemas.documents import DocumentUpsert
from app.schemas.search import SearchMode, SearchRequest
from app.services.documents import DocumentService
from app.services.search import NoopReranker, SearchService, get_reranker, rrf_fuse
from tests.fakes import FakeCollectionRepository, FakeDocumentRepository, FakeEmbedder, FakeSearchRepository

PORTS = "# Ports\n\nEvery service publishes exactly one host port."
LIQUIBASE = "# Liquibase\n\nChangesets are append-only. The zyxwquark rule."
WEATHER = "# Weather\n\nIt rained all afternoon in the valley."


def _hit(name: str, score: float = 0.0) -> ChunkHit:
    return ChunkHit(uuid.uuid5(uuid.NAMESPACE_OID, name), name, 0, name, None, {}, score)


class ReversingReranker:
    def __init__(self) -> None:
        self.queries: list[str] = []

    def rerank(self, query: str, hits: list[ChunkHit]) -> list[ChunkHit]:
        self.queries.append(query)
        return list(reversed(hits))


@pytest.fixture
def seeded(
    collections_repo: FakeCollectionRepository,
    documents_repo: FakeDocumentRepository,
    embedder: FakeEmbedder,
    settings: Settings,
) -> None:
    collections_repo.create("factory-lessons", None, embedder.model_name, embedder.dimension)
    documents = DocumentService(collections_repo, documents_repo, embedder, settings)
    for source, content, service in (
        ("lesson-ports", PORTS, "profile"),
        ("lesson-liquibase", LIQUIBASE, "identity"),
        ("note-weather", WEATHER, "none"),
    ):
        documents.upsert(
            "factory-lessons", DocumentUpsert(source=source, content=content, metadata={"service": service})
        )


@pytest.fixture
def service(
    collections_repo: FakeCollectionRepository,
    search_repo: FakeSearchRepository,
    embedder: FakeEmbedder,
    settings: Settings,
    seeded: None,
) -> SearchService:
    return SearchService(collections_repo, search_repo, embedder, NoopReranker(), settings)


def test_rrf_fuse_lifts_keyword_only_top_hit() -> None:
    vector = [_hit(f"v{i}") for i in range(19)] + [_hit("rare")]
    keyword = [_hit("rare")]

    fused = rrf_fuse([vector, keyword], k=60)

    assert fused[0].source == "rare"
    assert fused[0].score == pytest.approx(1 / 80 + 1 / 61)
    assert fused[1].source == "v0"
    assert fused[1].score == pytest.approx(1 / 61)
    assert len(fused) == 20


def test_hybrid_ranks_rare_keyword_into_top_k(service: SearchService) -> None:
    response = service.search("factory-lessons", SearchRequest(query="zyxwquark", top_k=1))

    assert response.mode == SearchMode.HYBRID
    assert [hit.source for hit in response.results] == ["lesson-liquibase"]


def test_vector_mode_ranks_paraphrase_above_unrelated(service: SearchService) -> None:
    response = service.search(
        "factory-lessons", SearchRequest(query="which port does a service publish", mode=SearchMode.VECTOR)
    )

    sources = [hit.source for hit in response.results]
    assert sources[0] == "lesson-ports"
    assert sources.index("lesson-ports") < sources.index("note-weather")
    assert response.results[0].score > response.results[-1].score


def test_keyword_mode_does_not_call_embedder(service: SearchService, embedder: FakeEmbedder) -> None:
    calls = embedder.calls

    response = service.search("factory-lessons", SearchRequest(query="append-only", mode=SearchMode.KEYWORD))

    assert embedder.calls == calls
    assert response.results[0].source == "lesson-liquibase"


def test_keyword_mode_skips_the_embedder_check(
    collections_repo: FakeCollectionRepository, search_repo: FakeSearchRepository, settings: Settings, seeded: None
) -> None:
    service = SearchService(collections_repo, search_repo, FakeEmbedder(model_name="other"), NoopReranker(), settings)

    response = service.search("factory-lessons", SearchRequest(query="append-only", mode=SearchMode.KEYWORD))

    assert response.results[0].source == "lesson-liquibase"


def test_min_score_drops_low_hits(service: SearchService) -> None:
    request = SearchRequest(query="service port", mode=SearchMode.VECTOR, min_score=0.3)

    response = service.search("factory-lessons", request)

    assert [hit.source for hit in response.results] == ["lesson-ports"]
    assert all(hit.score >= 0.3 for hit in response.results)


def test_results_cut_to_top_k(service: SearchService, search_repo: FakeSearchRepository) -> None:
    response = service.search("factory-lessons", SearchRequest(query="the service rule", top_k=2))

    assert len(response.results) == 2
    assert search_repo.limits == [20, 20]


def test_candidate_count_grows_with_top_k(service: SearchService, search_repo: FakeSearchRepository) -> None:
    service.search("factory-lessons", SearchRequest(query="port", top_k=10, mode=SearchMode.VECTOR))

    assert search_repo.limits == [40]


def test_filter_restricts_results(service: SearchService) -> None:
    request = SearchRequest(query="which port does a service publish", filter={"service": "identity"})

    response = service.search("factory-lessons", request)

    assert response.results
    assert all(hit.metadata["service"] == "identity" for hit in response.results)


def test_reranker_hook_is_applied(
    collections_repo: FakeCollectionRepository,
    search_repo: FakeSearchRepository,
    embedder: FakeEmbedder,
    settings: Settings,
    seeded: None,
) -> None:
    reranker = ReversingReranker()
    service = SearchService(collections_repo, search_repo, embedder, reranker, settings)
    request = SearchRequest(query="which port does a service publish", mode=SearchMode.VECTOR)

    response = service.search("factory-lessons", request)

    assert reranker.queries == ["which port does a service publish"]
    assert response.results[-1].source == "lesson-ports"


def test_noop_reranker_keeps_order() -> None:
    hits = [_hit("a"), _hit("b")]

    assert get_reranker().rerank("q", hits) == hits
    assert isinstance(get_reranker(), NoopReranker)


def test_unknown_collection_raises_not_found(service: SearchService) -> None:
    with pytest.raises(CollectionNotFoundError):
        service.search("missing", SearchRequest(query="x"))


def test_embedder_mismatch_raises_for_vector_and_hybrid(
    collections_repo: FakeCollectionRepository, search_repo: FakeSearchRepository, settings: Settings, seeded: None
) -> None:
    service = SearchService(collections_repo, search_repo, FakeEmbedder(dimension=768), NoopReranker(), settings)

    for mode in (SearchMode.VECTOR, SearchMode.HYBRID):
        with pytest.raises(EmbedderMismatchError):
            service.search("factory-lessons", SearchRequest(query="x", mode=mode))
