"""Persistence of documents and their chunks."""

import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import DocumentConflictError
from app.models.chunk import Chunk
from app.models.document import Document


@dataclass(frozen=True)
class NewChunk:
    ordinal: int
    content: str
    token_count: int
    embedding: list[float]


class DocumentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_source(self, collection_id: uuid.UUID, source: str) -> Document | None:
        query = select(Document).where(Document.collection_id == collection_id, Document.source == source)
        return self._session.scalars(query).one_or_none()

    def chunk_count(self, document_id: uuid.UUID) -> int:
        query = select(func.count()).select_from(Chunk).where(Chunk.document_id == document_id)
        return self._session.scalar(query) or 0

    def save(
        self,
        collection_id: uuid.UUID,
        source: str,
        title: str | None,
        metadata: dict[str, Any],
        content_hash: str,
        chunks: list[NewChunk] | None,
    ) -> tuple[Document, bool]:
        """Inserts or updates the document and, when chunks is given, replaces its chunks; one commit.

        Returns the document and whether it was created.
        """
        try:
            document = self.get_by_source(collection_id, source)
            created = document is None
            if document is None:
                document = Document(collection_id=collection_id, source=source)
                self._session.add(document)
            document.title = title
            document.metadata_ = metadata
            document.content_hash = content_hash
            self._session.flush()
            if chunks is not None:
                self._session.execute(delete(Chunk).where(Chunk.document_id == document.id))
                self._session.add_all(
                    Chunk(
                        document_id=document.id,
                        ordinal=chunk.ordinal,
                        content=chunk.content,
                        token_count=chunk.token_count,
                        embedding=chunk.embedding,
                    )
                    for chunk in chunks
                )
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise DocumentConflictError(f"Document '{source}' was written concurrently; retry") from exc
        except Exception:
            self._session.rollback()
            raise
        self._session.refresh(document)
        return document, created
