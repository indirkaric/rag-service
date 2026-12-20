import pytest
from fastapi.testclient import TestClient

from app.main import create_app

OPENAPI = "/rag-service/openapi.json"
COLLECTIONS = "/rag-service/v1/collections"
GET_BY_NAME = f"{COLLECTIONS}/{{name}}"
DOCUMENTS = f"{COLLECTIONS}/{{name}}/documents"
SEARCH = f"{COLLECTIONS}/{{name}}/search"


@pytest.fixture(scope="module")
def paths() -> dict[str, dict[str, dict]]:
    return TestClient(create_app()).get(OPENAPI).json()["paths"]


@pytest.mark.parametrize(
    ("method", "path", "statuses"),
    [
        ("post", COLLECTIONS, {"201", "409", "422"}),
        ("get", COLLECTIONS, {"200", "204", "422"}),
        ("get", GET_BY_NAME, {"200", "404"}),
        ("put", DOCUMENTS, {"204", "404", "409", "422"}),
        ("post", SEARCH, {"200", "204", "404", "409", "422"}),
    ],
)
def test_openapi_lists_exact_statuses(paths: dict, method: str, path: str, statuses: set[str]) -> None:
    assert set(paths[path][method]["responses"]) == statuses


@pytest.mark.parametrize(("method", "path"), [("get", COLLECTIONS), ("put", DOCUMENTS), ("post", SEARCH)])
def test_openapi_204_has_no_content(paths: dict, method: str, path: str) -> None:
    assert "content" not in paths[path][method]["responses"]["204"]


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        ("post", COLLECTIONS, "409"),
        ("get", GET_BY_NAME, "404"),
        ("put", DOCUMENTS, "404"),
        ("put", DOCUMENTS, "409"),
        ("post", SEARCH, "404"),
        ("post", SEARCH, "409"),
    ],
)
def test_openapi_error_responses_use_error_schema(paths: dict, method: str, path: str, status: str) -> None:
    schema = paths[path][method]["responses"][status]["content"]["application/json"]["schema"]

    assert schema["$ref"].endswith("/ErrorResponse")


def test_openapi_keeps_delete_responses_unchanged(paths: dict) -> None:
    assert set(paths[GET_BY_NAME]["delete"]["responses"]) == {"204", "422"}


def test_openapi_schema_is_cached() -> None:
    app = create_app()

    first = app.openapi()

    assert app.openapi() is first
