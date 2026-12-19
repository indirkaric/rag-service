"""/v1/collections/{name}/documents: upsert one document by its source."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.repositories.collections import CollectionRepository
from app.repositories.documents import DocumentRepository
from app.schemas.documents import DocumentUpsert, DocumentUpsertResponse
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
    response_model=DocumentUpsertResponse,
    status_code=status.HTTP_200_OK,
    responses={status.HTTP_201_CREATED: {"model": DocumentUpsertResponse, "description": "Document created"}},
    summary="Create or replace a document by source (201 created, 200 updated or unchanged)",
)
def upsert_document(
    name: str,
    request: DocumentUpsert,
    response: Response,
    service: Annotated[DocumentService, Depends(get_document_service)],
) -> DocumentUpsertResponse:
    result = service.upsert(name, request)
    if result.status == "created":
        response.status_code = status.HTTP_201_CREATED
    return result
