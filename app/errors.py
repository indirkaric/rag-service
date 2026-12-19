"""Domain errors and the one place that maps them to HTTP responses."""

from typing import cast

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    """Base of every error a service raises; subclasses set the code and the HTTP status."""

    code: str = "DOMAIN_ERROR"
    status_code: int = 400

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class CollectionExistsError(DomainError):
    code = "COLLECTION_EXISTS"
    status_code = 409


class CollectionNotFoundError(DomainError):
    code = "COLLECTION_NOT_FOUND"
    status_code = 404


class EmbedderMismatchError(DomainError):
    code = "EMBEDDER_MISMATCH"
    status_code = 409


class DocumentConflictError(DomainError):
    code = "DOCUMENT_CONFLICT"
    status_code = 409


async def _domain_error_handler(_: Request, exc: Exception) -> JSONResponse:
    error = cast(DomainError, exc)
    return JSONResponse(status_code=error.status_code, content={"code": error.code, "message": error.message})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error_handler)
