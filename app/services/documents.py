"""Document upsert: normalize, detect no-op changes, chunk, embed in batches and store."""

import uuid
from typing import Any, Protocol

from app.config import Settings
from app.models.document import Document
from app.repositories.documents import NewChunk
from app.schemas.documents import DocumentUpsert, DocumentUpsertResponse, UpsertStatus
from app.services.chunking import chunk_text, content_hash, normalize
from app.services.collections import CollectionStore, check_embedder, require_collection
from app.services.embeddings import Embedder


class DocumentStore(Protocol):
    def get_by_source(self, collection_id: uuid.UUID, source: str) -> Document | None: ...

    def chunk_count(self, document_id: uuid.UUID) -> int: ...

    def save(
        self,
        collection_id: uuid.UUID,
        source: str,
        title: str | None,
        metadata: dict[str, Any],
        content_hash: str,
        chunks: list[NewChunk] | None,
    ) -> tuple[Document, bool]: ...


class DocumentService:
    def __init__(
        self, collections_repo: CollectionStore, documents_repo: DocumentStore, embedder: Embedder, settings: Settings
    ) -> None:
        self._collections = collections_repo
        self._documents = documents_repo
        self._embedder = embedder
        self._settings = settings

    def upsert(self, name: str, request: DocumentUpsert) -> DocumentUpsertResponse:
        collection = require_collection(self._collections, name)
        check_embedder(collection, self._embedder)
        text = normalize(request.content)
        digest = content_hash(text)

        existing = self._documents.get_by_source(collection.id, request.source)
        if existing is not None and existing.content_hash == digest:
            if existing.title == request.title and existing.metadata_ == request.metadata:
                return self._response("unchanged", existing)
            document, _ = self._documents.save(
                collection.id, request.source, request.title, request.metadata, digest, None
            )
            return self._response("updated", document)

        chunks = self._embed(text)
        document, created = self._documents.save(
            collection.id, request.source, request.title, request.metadata, digest, chunks
        )
        return self._response("created" if created else "updated", document)

    def _embed(self, text: str) -> list[NewChunk]:
        pieces = chunk_text(text, self._settings.chunk_size_tokens, self._settings.chunk_overlap_tokens)
        batch = self._settings.embedding_batch_size
        embeddings: list[list[float]] = []
        for start in range(0, len(pieces), batch):
            embeddings.extend(
                self._embedder.embed_documents([piece.content for piece in pieces[start : start + batch]])
            )
        return [
            NewChunk(piece.ordinal, piece.content, piece.token_count, embedding)
            for piece, embedding in zip(pieces, embeddings, strict=True)
        ]

    def _response(self, status: UpsertStatus, document: Document) -> DocumentUpsertResponse:
        return DocumentUpsertResponse(
            status=status, id=document.id, source=document.source, chunk_count=self._documents.chunk_count(document.id)
        )
