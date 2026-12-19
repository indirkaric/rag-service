"""Request and response models of /v1/collections/{name}/search."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

MAX_FILTER_KEYS = 20


class SearchMode(StrEnum):
    HYBRID = "hybrid"
    VECTOR = "vector"
    KEYWORD = "keyword"


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=50)
    mode: SearchMode = SearchMode.HYBRID
    filter: dict[str, str | int | float | bool] | None = Field(default=None, max_length=MAX_FILTER_KEYS)
    min_score: float | None = None


class SearchHit(BaseModel):
    content: str
    score: float
    ordinal: int
    source: str
    title: str | None
    # Document metadata is free-form JSON; Any is forced by JSON.
    metadata: dict[str, Any]


class SearchResponse(BaseModel):
    mode: SearchMode
    results: list[SearchHit]
