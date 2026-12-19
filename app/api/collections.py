"""/v1/collections: create, list, get and delete collections."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db import get_session
from app.repositories.collections import CollectionRepository
from app.schemas.collections import CollectionCreate, CollectionResponse
from app.schemas.common import Page
from app.services.collections import CollectionService
from app.services.embeddings import Embedder, get_embedder

router = APIRouter(prefix="/collections", tags=["collections"])


def get_collection_service(
    session: Session = Depends(get_session), embedder: Embedder = Depends(get_embedder)
) -> CollectionService:
    return CollectionService(CollectionRepository(session), embedder)


Service = Annotated[CollectionService, Depends(get_collection_service)]


@router.post("", response_model=CollectionResponse, status_code=status.HTTP_201_CREATED, summary="Create a collection")
def create_collection(request: CollectionCreate, service: Service) -> CollectionResponse:
    return service.create(request)


@router.get("", response_model=Page[CollectionResponse], summary="List collections, page by page")
def list_collections(
    service: Service,
    page: Annotated[int, Query(ge=0)] = 0,
    size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[CollectionResponse]:
    return service.list(page, size)


@router.get("/{name}", response_model=CollectionResponse, summary="Get a collection by name")
def get_collection(name: str, service: Service) -> CollectionResponse:
    return service.get(name)


@router.delete(
    "/{name}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Delete a collection with its documents and chunks",
)
def delete_collection(name: str, service: Service) -> None:
    service.delete(name)
