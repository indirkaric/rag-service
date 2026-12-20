from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.api.collections import get_collection_service
from app.services.collections import CollectionService
from tests.fakes import FakeEmbedder

URL = "/rag-service/v1/collections"


def test_create_returns_201(client: TestClient) -> None:
    response = client.post(URL, json={"name": "factory-lessons", "description": "Accepted factory lessons"})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "factory-lessons"
    assert body["description"] == "Accepted factory lessons"
    assert body["embedding_model"] == "fake-embedder"
    assert body["embedding_dim"] == 384
    assert "created_at" in body
    assert "id" not in body


def test_duplicate_returns_409(client: TestClient) -> None:
    client.post(URL, json={"name": "factory-lessons"})

    response = client.post(URL, json={"name": "factory-lessons"})

    assert response.status_code == 409
    assert response.json()["code"] == "COLLECTION_EXISTS"
    assert response.json()["message"]


def test_invalid_name_returns_422(client: TestClient) -> None:
    for name in ("Bad Name", "-leading-dash", "", "a" * 64):
        assert client.post(URL, json={"name": name}).status_code == 422
    assert client.post(URL, json={"name": "ok", "description": "x" * 1001}).status_code == 422


def test_create_with_wrong_dimension_returns_409(client: TestClient, embedder: FakeEmbedder) -> None:
    embedder.dimension = 768

    response = client.post(URL, json={"name": "factory-lessons"})

    assert response.status_code == 409
    assert response.json()["code"] == "EMBEDDER_MISMATCH"


def test_list_is_paginated(client: TestClient) -> None:
    for name in ("c", "a", "b"):
        client.post(URL, json={"name": name})

    response = client.get(URL, params={"page": 0, "size": 2})

    assert response.status_code == 200
    body = response.json()
    assert [item["name"] for item in body["items"]] == ["a", "b"]
    assert (body["total"], body["page"], body["size"]) == (3, 0, 2)
    assert client.get(URL).json()["size"] == 20
    assert client.get(URL, params={"size": 101}).status_code == 422
    assert client.get(URL, params={"page": -1}).status_code == 422


def test_list_empty_returns_204(client: TestClient) -> None:
    response = client.get(URL)

    assert response.status_code == 204
    assert response.content == b""


def test_list_page_past_the_end_returns_204(client: TestClient) -> None:
    client.post(URL, json={"name": "factory-lessons"})

    response = client.get(URL, params={"page": 5})

    assert response.status_code == 204
    assert response.content == b""


def test_get_returns_200(client: TestClient) -> None:
    client.post(URL, json={"name": "factory-lessons"})

    response = client.get(f"{URL}/factory-lessons")

    assert response.status_code == 200
    assert response.json()["name"] == "factory-lessons"


def test_get_unknown_returns_404(client: TestClient) -> None:
    response = client.get(f"{URL}/missing")

    assert response.status_code == 404
    assert response.json()["code"] == "COLLECTION_NOT_FOUND"


def test_delete_returns_204(client: TestClient) -> None:
    client.post(URL, json={"name": "factory-lessons"})

    response = client.delete(f"{URL}/factory-lessons")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(f"{URL}/factory-lessons").status_code == 404


def test_delete_unknown_returns_404(client: TestClient) -> None:
    response = client.delete(f"{URL}/missing")

    assert response.status_code == 404
    assert response.json()["code"] == "COLLECTION_NOT_FOUND"


def test_service_provider_builds_the_service_without_touching_the_session() -> None:
    session = MagicMock()

    service = get_collection_service(session=session, embedder=FakeEmbedder())

    assert isinstance(service, CollectionService)
    session.assert_not_called()
