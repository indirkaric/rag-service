import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.errors import (
    CollectionExistsError,
    CollectionNotFoundError,
    DocumentConflictError,
    DomainError,
    EmbedderMismatchError,
    register_exception_handlers,
)


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (CollectionExistsError, 409, "COLLECTION_EXISTS"),
        (CollectionNotFoundError, 404, "COLLECTION_NOT_FOUND"),
        (EmbedderMismatchError, 409, "EMBEDDER_MISMATCH"),
        (DocumentConflictError, 409, "DOCUMENT_CONFLICT"),
    ],
)
def test_domain_error_maps_to_status_and_body(error: type[DomainError], status: int, code: str) -> None:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    def boom() -> None:
        raise error("it went wrong")

    response = TestClient(app).get("/boom")

    assert response.status_code == status
    assert response.json() == {"code": code, "message": "it went wrong"}


def test_domain_error_keeps_its_message() -> None:
    error = CollectionNotFoundError("missing")

    assert error.message == "missing"
    assert str(error) == "missing"
