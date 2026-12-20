"""/v1/collections/{name}/documents: upsert one document by its source."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.repositories.collections import CollectionRepository
from app.repositories.documents import DocumentRepository
from app.schemas.common import ErrorResponse
from app.schemas.documents import DocumentUpsert
from app.services.documents import DocumentService
from app.services.embeddings import Embedder, get_embedder

router = APIRouter(prefix="/collections/{name}/documents", tags=["documents"])


def get_document_service(
    session: Session = Depends(get_session),
    embedder: Embedder = Depends(get_embedder),
    settings: Settings = Depends(get_settings),
) -> DocumentService:
    return DocumentService(CollectionRepository(session), DocumentRepository(session), embedder, settings)


@router.put(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "COLLECTION_NOT_FOUND"},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse, "description": "EMBEDDER_MISMATCH or DOCUMENT_CONFLICT"},
    },
    summary="Create or replace a document by source (204 on create, update and unchanged)",
)
def upsert_document(
    name: str,
    request: DocumentUpsert,
    service: Annotated[DocumentService, Depends(get_document_service)],
) -> None:
    service.upsert(name, request)
