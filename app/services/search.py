"""Search over one collection: vector, keyword or hybrid (Reciprocal Rank Fusion), then a rerank hook."""

import uuid
from functools import lru_cache
from typing import Any, Protocol

from app.config import Settings
from app.repositories.search import ChunkHit
from app.schemas.search import SearchHit, SearchMode, SearchRequest, SearchResponse
from app.services.collections import CollectionStore, check_embedder, require_collection
from app.services.embeddings import Embedder

MIN_CANDIDATES = 20
CANDIDATES_PER_RESULT = 4


class SearchStore(Protocol):
    def vector_candidates(
        self, collection_id: uuid.UUID, embedding: list[float], filter: dict[str, Any] | None, limit: int
    ) -> list[ChunkHit]: ...

    def keyword_candidates(
        self, collection_id: uuid.UUID, query: str, filter: dict[str, Any] | None, limit: int
    ) -> list[ChunkHit]: ...


class Reranker(Protocol):
    def rerank(self, query: str, hits: list[ChunkHit]) -> list[ChunkHit]: ...


class NoopReranker:
    """The re-ranking hook's default: keeps the order (a cross-encoder can replace it)."""

    def rerank(self, query: str, hits: list[ChunkHit]) -> list[ChunkHit]:
        return hits


@lru_cache
def get_reranker() -> Reranker:
    return NoopReranker()


def rrf_fuse(lists: list[list[ChunkHit]], k: int) -> list[ChunkHit]:
    """Reciprocal Rank Fusion: each chunk scores the sum of 1 / (k + rank) over the lists (rank from 1)."""
    scores: dict[uuid.UUID, float] = {}
    hits: dict[uuid.UUID, ChunkHit] = {}
    for ranked in lists:
        for rank, hit in enumerate(ranked, start=1):
            scores[hit.chunk_id] = scores.get(hit.chunk_id, 0.0) + 1.0 / (k + rank)
            hits.setdefault(hit.chunk_id, hit)
    ordered = sorted(scores, key=lambda chunk_id: scores[chunk_id], reverse=True)
    return [_with_score(hits[chunk_id], scores[chunk_id]) for chunk_id in ordered]


class SearchService:
    def __init__(
        self,
        collections_repo: CollectionStore,
        search_repo: SearchStore,
        embedder: Embedder,
        reranker: Reranker,
        settings: Settings,
    ) -> None:
        self._collections = collections_repo
        self._search = search_repo
        self._embedder = embedder
        self._reranker = reranker
        self._settings = settings

    def search(self, name: str, request: SearchRequest) -> SearchResponse:
        collection = require_collection(self._collections, name)
        limit = max(CANDIDATES_PER_RESULT * request.top_k, MIN_CANDIDATES)
        lists: list[list[ChunkHit]] = []
        if request.mode in (SearchMode.VECTOR, SearchMode.HYBRID):
            check_embedder(collection, self._embedder)
            embedding = self._embedder.embed_query(request.query)
            lists.append(self._search.vector_candidates(collection.id, embedding, request.filter, limit))
        if request.mode in (SearchMode.KEYWORD, SearchMode.HYBRID):
            lists.append(self._search.keyword_candidates(collection.id, request.query, request.filter, limit))
        hits = rrf_fuse(lists, self._settings.rrf_k) if request.mode == SearchMode.HYBRID else lists[0]

        hits = self._reranker.rerank(request.query, hits)
        if request.min_score is not None:
            hits = [hit for hit in hits if hit.score >= request.min_score]
        return SearchResponse(mode=request.mode, results=[_to_response(hit) for hit in hits[: request.top_k]])


def _with_score(hit: ChunkHit, score: float) -> ChunkHit:
    return ChunkHit(hit.chunk_id, hit.content, hit.ordinal, hit.source, hit.title, hit.metadata, score)


def _to_response(hit: ChunkHit) -> SearchHit:
    return SearchHit(
        content=hit.content,
        score=hit.score,
        ordinal=hit.ordinal,
        source=hit.source,
        title=hit.title,
        metadata=hit.metadata,
    )
