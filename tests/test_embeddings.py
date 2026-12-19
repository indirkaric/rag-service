import fastembed
import numpy as np
import pytest

from app.services import embeddings
from app.services.embeddings import FastEmbedEmbedder, get_embedder


class _RecordingTextEmbedding:
    """Stands in for fastembed.TextEmbedding: records how it was built and called, never downloads."""

    instances: list["_RecordingTextEmbedding"] = []

    def __init__(self, model_name: str, cache_dir: str | None = None) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.calls: list[tuple[str, object]] = []
        _RecordingTextEmbedding.instances.append(self)

    def passage_embed(self, texts: list[str]):
        self.calls.append(("passage", list(texts)))
        return iter([np.array([1.0, 0.0], dtype=np.float32) for _ in texts])

    def query_embed(self, query: str):
        self.calls.append(("query", query))
        return iter([np.array([0.0, 1.0], dtype=np.float32)])


@pytest.fixture(autouse=True)
def fake_text_embedding(monkeypatch: pytest.MonkeyPatch) -> type[_RecordingTextEmbedding]:
    _RecordingTextEmbedding.instances = []
    monkeypatch.setattr(fastembed, "TextEmbedding", _RecordingTextEmbedding)
    return _RecordingTextEmbedding


def test_fastembed_loads_lazily(fake_text_embedding: type[_RecordingTextEmbedding]) -> None:
    embedder = FastEmbedEmbedder("BAAI/bge-small-en-v1.5", 384, "/tmp/models")  # noqa: S108

    assert fake_text_embedding.instances == []

    embedder.embed_query("first")
    embedder.embed_query("second")

    assert len(fake_text_embedding.instances) == 1
    assert fake_text_embedding.instances[0].model_name == "BAAI/bge-small-en-v1.5"
    assert fake_text_embedding.instances[0].cache_dir == "/tmp/models"  # noqa: S108


def test_documents_and_query_use_passage_and_query_embed(fake_text_embedding: type[_RecordingTextEmbedding]) -> None:
    embedder = FastEmbedEmbedder("BAAI/bge-small-en-v1.5", 384, None)

    documents = embedder.embed_documents(["a", "b"])
    query = embedder.embed_query("q")

    assert documents == [[1.0, 0.0], [1.0, 0.0]]
    assert query == [0.0, 1.0]
    assert all(isinstance(value, float) for value in documents[0] + query)
    assert fake_text_embedding.instances[0].calls == [("passage", ["a", "b"]), ("query", "q")]


def test_get_embedder_builds_the_configured_fastembed_embedder() -> None:
    get_embedder.cache_clear()
    try:
        embedder = get_embedder()

        assert isinstance(embedder, embeddings.FastEmbedEmbedder)
        assert embedder.model_name == "BAAI/bge-small-en-v1.5"
        assert embedder.dimension == 384
        assert embedder is get_embedder()
    finally:
        get_embedder.cache_clear()
