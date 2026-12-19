"""Local text embeddings: the Embedder protocol and its fastembed implementation."""

from functools import lru_cache
from typing import TYPE_CHECKING, Protocol

from app.config import get_settings

if TYPE_CHECKING:
    from fastembed import TextEmbedding


class Embedder(Protocol):
    model_name: str
    dimension: int

    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class FastEmbedEmbedder:
    """fastembed (ONNX) embeddings; the model is loaded on the first call, not at construction."""

    def __init__(self, model_name: str, dimension: int, cache_dir: str | None) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self._cache_dir = cache_dir
        self._model: TextEmbedding | None = None

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._load().passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return next(iter(self._load().query_embed(text))).tolist()

    def _load(self) -> "TextEmbedding":
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name, cache_dir=self._cache_dir)
        return self._model


@lru_cache
def get_embedder() -> Embedder:
    """The embedder named by Settings.embedder (FastAPI dependency, one instance per process)."""
    settings = get_settings()
    return FastEmbedEmbedder(settings.embedding_model, settings.embedding_dim, settings.embedding_cache_dir)
