"""Collection lifecycle: create, list, get, delete."""

from typing import Protocol

from app.errors import CollectionExistsError, CollectionNotFoundError, EmbedderMismatchError
from app.models.chunk import EMBEDDING_DIM
from app.models.collection import Collection
from app.schemas.collections import CollectionCreate, CollectionResponse
from app.schemas.common import Page
from app.services.embeddings import Embedder


class CollectionStore(Protocol):
    def get_by_name(self, name: str) -> Collection | None: ...

    def list(self, offset: int, limit: int) -> tuple[list[Collection], int]: ...

    def create(self, name: str, description: str | None, embedding_model: str, embedding_dim: int) -> Collection: ...

    def delete(self, collection: Collection) -> None: ...


def require_collection(repo: CollectionStore, name: str) -> Collection:
    """The collection with that name, or CollectionNotFoundError."""
    collection = repo.get_by_name(name)
    if collection is None:
        raise CollectionNotFoundError(f"Collection '{name}' not found")
    return collection


def check_embedder(collection: Collection, embedder: Embedder) -> None:
    """Refuses an embedder whose model or dimension differs from the one the collection was built with."""
    if collection.embedding_model != embedder.model_name or collection.embedding_dim != embedder.dimension:
        raise EmbedderMismatchError(
            f"Collection '{collection.name}' uses {collection.embedding_model} ({collection.embedding_dim} dims), "
            f"the service is configured with {embedder.model_name} ({embedder.dimension} dims)"
        )


class CollectionService:
    def __init__(self, repo: CollectionStore, embedder: Embedder) -> None:
        self._repo = repo
        self._embedder = embedder

    def create(self, request: CollectionCreate) -> CollectionResponse:
        if self._embedder.dimension != EMBEDDING_DIM:
            raise EmbedderMismatchError(
                f"The embedder produces {self._embedder.dimension} dims, the schema stores {EMBEDDING_DIM}"
            )
        if self._repo.get_by_name(request.name) is not None:
            raise CollectionExistsError(f"Collection '{request.name}' already exists")
        collection = self._repo.create(
            request.name, request.description, self._embedder.model_name, self._embedder.dimension
        )
        return CollectionResponse.model_validate(collection)

    def list(self, page: int, size: int) -> Page[CollectionResponse]:
        collections, total = self._repo.list(page * size, size)
        items = [CollectionResponse.model_validate(collection) for collection in collections]
        return Page[CollectionResponse](items=items, total=total, page=page, size=size)

    def get(self, name: str) -> CollectionResponse:
        return CollectionResponse.model_validate(self.require(name))

    def delete(self, name: str) -> None:
        self._repo.delete(self.require(name))

    def require(self, name: str) -> Collection:
        return require_collection(self._repo, name)
