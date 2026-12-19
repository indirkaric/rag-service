"""Candidate retrieval for search: nearest vectors and full-text matches, scoped to one collection."""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.models.chunk import Chunk
from app.models.document import Document

MIN_EF_SEARCH = 40


@dataclass(frozen=True)
class ChunkHit:
    chunk_id: uuid.UUID
    content: str
    ordinal: int
    source: str
    title: str | None
    metadata: dict[str, Any]
    score: float


class SearchRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def vector_candidates(
        self, collection_id: uuid.UUID, embedding: list[float], filter: dict[str, Any] | None, limit: int
    ) -> list[ChunkHit]:
        """The chunks nearest to the embedding by cosine distance; score = 1 - distance."""
        self._session.execute(select(func.set_config("hnsw.ef_search", str(max(limit, MIN_EF_SEARCH)), True)))
        distance = Chunk.embedding.cosine_distance(embedding)
        query = _scoped(select(*_COLUMNS, (1 - distance).label("score")), collection_id, filter)
        return self._hits(query.order_by(distance).limit(limit))

    def keyword_candidates(
        self, collection_id: uuid.UUID, query: str, filter: dict[str, Any] | None, limit: int
    ) -> list[ChunkHit]:
        """The chunks whose full-text vector matches the web-search style query, ranked by ts_rank_cd."""
        tsq = func.websearch_to_tsquery("english", query)
        rank = func.ts_rank_cd(Chunk.content_tsv, tsq)
        statement = _scoped(select(*_COLUMNS, rank.label("score")), collection_id, filter)
        return self._hits(statement.where(Chunk.content_tsv.op("@@")(tsq)).order_by(rank.desc()).limit(limit))

    def _hits(self, query: Select[Any]) -> list[ChunkHit]:
        return [
            ChunkHit(
                chunk_id=row.chunk_id,
                content=row.content,
                ordinal=row.ordinal,
                source=row.source,
                title=row.title,
                metadata=row.metadata,
                score=float(row.score),
            )
            for row in self._session.execute(query)
        ]


_COLUMNS = (
    Chunk.id.label("chunk_id"),
    Chunk.content,
    Chunk.ordinal,
    Document.source,
    Document.title,
    Document.metadata_.label("metadata"),
)


def _scoped(query: Select[Any], collection_id: uuid.UUID, filter: dict[str, Any] | None) -> Select[Any]:
    query = query.join(Document, Chunk.document_id == Document.id).where(Document.collection_id == collection_id)
    if filter:
        query = query.where(Document.metadata_.contains(filter))
    return query
