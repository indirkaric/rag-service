"""Test doubles: a deterministic embedder and in-memory repositories (no database, no model download)."""

import hashlib
import math
import re
import uuid
from datetime import UTC, datetime
from typing import Any

from app.errors import CollectionExistsError
from app.models.collection import Collection
from app.models.document import Document
from app.repositories.documents import NewChunk
from app.repositories.search import ChunkHit

_WORD = re.compile(r"\w+")


def _words(text: str) -> list[str]:
    return _WORD.findall(text.lower())


class FakeEmbedder:
    """Bag-of-words hashing embedder: each lowercased word adds 1 to a sha256 bucket, then L2-normalized."""

    def __init__(self, dimension: int = 384, model_name: str = "fake-embedder") -> None:
        self.dimension = dimension
        self.model_name = model_name
        self.calls = 0
        self.batches: list[int] = []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.calls += 1
        self.batches.append(len(texts))
        return [self.vector(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        self.calls += 1
        return self.vector(text)

    def vector(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for word in _words(text):
            vector[int(hashlib.sha256(word.encode()).hexdigest(), 16) % self.dimension] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class FakeCollectionRepository:
    def __init__(self) -> None:
        self.collections: dict[str, Collection] = {}

    def get_by_name(self, name: str) -> Collection | None:
        return self.collections.get(name)

    def list(self, offset: int, limit: int) -> tuple[list[Collection], int]:
        ordered = sorted(self.collections.values(), key=lambda collection: collection.name)
        return ordered[offset : offset + limit], len(ordered)

    def create(self, name: str, description: str | None, embedding_model: str, embedding_dim: int) -> Collection:
        if name in self.collections:
            raise CollectionExistsError(f"Collection '{name}' already exists")
        collection = Collection(
            id=uuid.uuid4(),
            name=name,
            description=description,
            embedding_model=embedding_model,
            embedding_dim=embedding_dim,
            created_at=datetime.now(UTC),
        )
        self.collections[name] = collection
        return collection

    def delete(self, collection: Collection) -> None:
        del self.collections[collection.name]


class FakeDocumentRepository:
    def __init__(self) -> None:
        self.documents: dict[tuple[uuid.UUID, str], Document] = {}
        self.chunks: dict[uuid.UUID, list[NewChunk]] = {}
        self.saves: list[list[NewChunk] | None] = []

    def get_by_source(self, collection_id: uuid.UUID, source: str) -> Document | None:
        return self.documents.get((collection_id, source))

    def chunk_count(self, document_id: uuid.UUID) -> int:
        return len(self.chunks.get(document_id, []))

    def save(
        self,
        collection_id: uuid.UUID,
        source: str,
        title: str | None,
        metadata: dict[str, Any],
        content_hash: str,
        chunks: list[NewChunk] | None,
    ) -> tuple[Document, bool]:
        self.saves.append(chunks)
        document = self.documents.get((collection_id, source))
        created = document is None
        if document is None:
            document = Document(id=uuid.uuid4(), collection_id=collection_id, source=source)
            self.documents[(collection_id, source)] = document
        document.title = title
        document.metadata_ = dict(metadata)
        document.content_hash = content_hash
        if chunks is not None:
            self.chunks[document.id] = list(chunks)
        return document, created


class FakeSearchRepository:
    """Searches the fake document repository: cosine in Python, keyword = plain token containment."""

    def __init__(self, documents: FakeDocumentRepository) -> None:
        self._documents = documents
        self.limits: list[int] = []

    def vector_candidates(
        self, collection_id: uuid.UUID, embedding: list[float], filter: dict[str, Any] | None, limit: int
    ) -> list[ChunkHit]:
        self.limits.append(limit)
        hits = [
            _hit(document, chunk_id, chunk, sum(a * b for a, b in zip(chunk.embedding, embedding, strict=True)))
            for document, chunk_id, chunk in self._chunks(collection_id, filter)
        ]
        return sorted(hits, key=lambda hit: hit.score, reverse=True)[:limit]

    def keyword_candidates(
        self, collection_id: uuid.UUID, query: str, filter: dict[str, Any] | None, limit: int
    ) -> list[ChunkHit]:
        self.limits.append(limit)
        terms = set(_words(query))
        hits = []
        for document, chunk_id, chunk in self._chunks(collection_id, filter):
            matched = terms & set(_words(chunk.content))
            if matched:
                hits.append(_hit(document, chunk_id, chunk, len(matched) / len(terms)))
        return sorted(hits, key=lambda hit: hit.score, reverse=True)[:limit]

    def _chunks(
        self, collection_id: uuid.UUID, filter: dict[str, Any] | None
    ) -> list[tuple[Document, uuid.UUID, NewChunk]]:
        found = []
        for (document_collection, _), document in self._documents.documents.items():
            if document_collection != collection_id:
                continue
            if filter and any(document.metadata_.get(key) != value for key, value in filter.items()):
                continue
            for chunk in self._documents.chunks.get(document.id, []):
                found.append((document, uuid.uuid5(document.id, str(chunk.ordinal)), chunk))
        return found


def _hit(document: Document, chunk_id: uuid.UUID, chunk: NewChunk, score: float) -> ChunkHit:
    return ChunkHit(
        chunk_id=chunk_id,
        content=chunk.content,
        ordinal=chunk.ordinal,
        source=document.source,
        title=document.title,
        metadata=document.metadata_,
        score=score,
    )
