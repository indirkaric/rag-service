from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.search import get_search_service
from app.config import Settings
from app.services.search import NoopReranker, SearchService
from tests.fakes import FakeEmbedder

COLLECTIONS = "/rag-service/v1/collections"
URL = f"{COLLECTIONS}/factory-lessons/search"


@pytest.fixture(autouse=True)
def lessons(client: TestClient) -> None:
    client.post(COLLECTIONS, json={"name": "factory-lessons"})
    documents = f"{COLLECTIONS}/factory-lessons/documents"
    client.put(
        documents,
        json={
            "source": "lesson-001",
            "title": "Liquibase is additive",
            "content": "# Liquibase\n\nChangesets are append-only.",
            "metadata": {"kind": "lesson", "service": "identity"},
        },
    )
    client.put(
        documents,
        json={
            "source": "lesson-002",
            "content": "# Ports\n\nEvery service publishes exactly one host port.",
            "metadata": {"kind": "lesson", "service": "profile"},
        },
    )


def test_search_returns_200_with_hits(client: TestClient) -> None:
    response = client.post(URL, json={"query": "which port does a service publish", "top_k": 3})

    assert response.status_code == 200
    body = response.json()
    assert body["mode"] == "hybrid"
    first = body["results"][0]
    assert first["source"] == "lesson-002"
    assert first["ordinal"] == 0
    assert first["content"].startswith("Ports\n\n")
    assert first["title"] is None
    assert first["metadata"] == {"kind": "lesson", "service": "profile"}
    assert isinstance(first["score"], float)


def test_filter_restricts_results(client: TestClient) -> None:
    body = {"query": "which port does a service publish", "filter": {"service": "identity"}}

    results = client.post(URL, json=body).json()["results"]

    assert results
    assert all(hit["metadata"]["service"] == "identity" for hit in results)


def test_no_match_returns_204(client: TestClient) -> None:
    response = client.post(URL, json={"query": "which port does a service publish", "filter": {"service": "nobody"}})

    assert response.status_code == 204
    assert response.content == b""


def test_min_score_filters_everything_returns_204(client: TestClient) -> None:
    response = client.post(URL, json={"query": "which port does a service publish", "min_score": 1e9})

    assert response.status_code == 204
    assert response.content == b""


def test_keyword_mode_finds_exact_term(client: TestClient) -> None:
    response = client.post(URL, json={"query": "append-only", "mode": "keyword"})

    assert response.json()["mode"] == "keyword"
    assert response.json()["results"][0]["source"] == "lesson-001"


def test_top_k_over_50_returns_422(client: TestClient) -> None:
    assert client.post(URL, json={"query": "x", "top_k": 51}).status_code == 422
    assert client.post(URL, json={"query": "x", "top_k": 0}).status_code == 422


def test_invalid_request_returns_422(client: TestClient) -> None:
    assert client.post(URL, json={"query": ""}).status_code == 422
    assert client.post(URL, json={"query": "x", "mode": "semantic"}).status_code == 422
    assert client.post(URL, json={"query": "x", "filter": {"tags": ["db"]}}).status_code == 422
    too_many_keys = {f"k{i}": "v" for i in range(21)}
    assert client.post(URL, json={"query": "x", "filter": too_many_keys}).status_code == 422


def test_unknown_collection_returns_404(client: TestClient) -> None:
    response = client.post(f"{COLLECTIONS}/missing/search", json={"query": "x"})

    assert response.status_code == 404
    assert response.json()["code"] == "COLLECTION_NOT_FOUND"


def test_embedder_mismatch_returns_409(client: TestClient, embedder: FakeEmbedder) -> None:
    embedder.model_name = "another-model"

    response = client.post(URL, json={"query": "port"})

    assert response.status_code == 409
    assert response.json()["code"] == "EMBEDDER_MISMATCH"


def test_service_provider_builds_the_service() -> None:
    service = get_search_service(
        session=MagicMock(), embedder=FakeEmbedder(), reranker=NoopReranker(), settings=Settings()
    )

    assert isinstance(service, SearchService)
