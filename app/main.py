"""The FastAPI application: every router is mounted under the service's api_prefix."""

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI

from app.api import collections, documents, health, search
from app.config import get_settings
from app.errors import register_exception_handlers


def _openapi_without_impossible_422(app: FastAPI, api_prefix: str) -> Callable[[], dict[str, Any]]:
    """Wrap app.openapi: drop the 422 FastAPI adds to GET /collections/{name}, which has no validated input."""
    path = f"{api_prefix}/v1/collections/{{name}}"

    def openapi() -> dict[str, Any]:
        if app.openapi_schema is None:
            schema = FastAPI.openapi(app)
            schema["paths"][path]["get"]["responses"].pop("422", None)
            app.openapi_schema = schema
        return app.openapi_schema

    return openapi


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.service_name,
        openapi_url=f"{settings.api_prefix}/openapi.json",
        docs_url=f"{settings.api_prefix}/docs",
        redoc_url=None,
    )
    app.include_router(health.router, prefix=settings.api_prefix)
    for module in (collections, documents, search):
        app.include_router(module.router, prefix=f"{settings.api_prefix}/v1")
    register_exception_handlers(app)
    app.openapi = _openapi_without_impossible_422(app, settings.api_prefix)
    return app


app = create_app()
