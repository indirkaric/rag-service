from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.api.documents import get_document_service
from app.config import Settings
from app.services.documents import DocumentService
from tests.fakes import FakeCollectionRepository, FakeEmbedder

URL = "/rag-service/v1/collections/factory-lessons/documents"
BODY = {
    "source": "lesson-001",
    "title": "Liquibase is additive",
    "content": "# Liquibase\n\nNever edit an existing changeset; add a new one. The zyxwquark rule.",
    "metadata": {"kind": "lesson", "service": "identity", "job": "001", "tags": ["db"]},
}


@pytest.fixture(autouse=True)
def collection(collections_repo: FakeCollectionRepository, embedder: FakeEmbedder) -> None:
    collections_repo.create("factory-lessons", None, embedder.model_name, embedder.dimension)


def test_create_returns_201(client: TestClient) -> None:
    response = client.put(URL, json=BODY)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "created"
    assert body["source"] == "lesson-001"
    assert body["chunk_count"] == 1
    assert body["id"]


def test_unchanged_returns_200(client: TestClient, embedder: FakeEmbedder) -> None:
    created = client.put(URL, json=BODY).json()
    calls = embedder.calls

    response = client.put(URL, json=BODY)

    assert response.status_code == 200
    assert response.json() == {**created, "status": "unchanged"}
    assert embedder.calls == calls


def test_updated_returns_200(client: TestClient) -> None:
    created = client.put(URL, json=BODY).json()

    response = client.put(URL, json={**BODY, "content": "# Liquibase\n\nChangesets are append-only."})

    assert response.status_code == 200
    assert response.json()["status"] == "updated"
    assert response.json()["id"] == created["id"]


def test_unknown_collection_returns_404(client: TestClient) -> None:
    response = client.put("/rag-service/v1/collections/missing/documents", json=BODY)

    assert response.status_code == 404
    assert response.json()["code"] == "COLLECTION_NOT_FOUND"


def test_embedder_mismatch_returns_409(client: TestClient, embedder: FakeEmbedder) -> None:
    embedder.model_name = "another-model"

    response = client.put(URL, json=BODY)

    assert response.status_code == 409
    assert response.json()["code"] == "EMBEDDER_MISMATCH"


def test_blank_content_returns_422(client: TestClient) -> None:
    assert client.put(URL, json={**BODY, "content": "  \n\t "}).status_code == 422
    assert client.put(URL, json={**BODY, "content": ""}).status_code == 422


def test_invalid_fields_return_422(client: TestClient) -> None:
    assert client.put(URL, json={**BODY, "source": ""}).status_code == 422
    assert client.put(URL, json={**BODY, "title": "t" * 513}).status_code == 422
    too_many_keys = {f"k{i}": i for i in range(51)}
    assert client.put(URL, json={**BODY, "metadata": too_many_keys}).status_code == 422


def test_service_provider_builds_the_service() -> None:
    service = get_document_service(session=MagicMock(), embedder=FakeEmbedder(), settings=Settings())

    assert isinstance(service, DocumentService)
