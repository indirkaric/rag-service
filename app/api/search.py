"""/v1/collections/{name}/search: hybrid, vector or keyword search."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.repositories.collections import CollectionRepository
from app.repositories.search import SearchRepository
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


@router.post("", response_model=SearchResponse, summary="Search a collection's chunks, best first")
def search(
    name: str, request: SearchRequest, service: Annotated[SearchService, Depends(get_search_service)]
) -> SearchResponse:
    return service.search(name, request)
