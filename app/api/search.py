"""/v1/collections/{name}/search: hybrid, vector or keyword search."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.repositories.collections import CollectionRepository
from app.repositories.search import SearchRepository
from app.schemas.common import ErrorResponse
from app.schemas.search import SearchRequest, SearchResponse
from app.services.embeddings import Embedder, get_embedder
from app.services.search import Reranker, SearchService, get_reranker

router = APIRouter(prefix="/collections/{name}/search", tags=["search"])


def get_search_service(
    session: Session = Depends(get_session),
    embedder: Embedder = Depends(get_embedder),
    reranker: Reranker = Depends(get_reranker),
    settings: Settings = Depends(get_settings),
) -> SearchService:
    return SearchService(CollectionRepository(session), SearchRepository(session), embedder, reranker, settings)


@router.post(
    "",
    response_model=SearchResponse,
    responses={
        status.HTTP_204_NO_CONTENT: {"description": "No result matched"},
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse, "description": "COLLECTION_NOT_FOUND"},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse, "description": "EMBEDDER_MISMATCH"},
    },
    summary="Search a collection's chunks, best first (204 when nothing matches)",
)
def search(
    name: str, request: SearchRequest, service: Annotated[SearchService, Depends(get_search_service)]
) -> SearchResponse | Response:
    result = service.search(name, request)
    if not result.results:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    return result
