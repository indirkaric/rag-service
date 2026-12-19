"""Request and response models of /v1/collections/{name}/documents."""

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

MAX_METADATA_KEYS = 50

UpsertStatus = Literal["created", "updated", "unchanged"]


class DocumentUpsert(BaseModel):
    source: str = Field(min_length=1, max_length=1024)
    title: str | None = Field(default=None, max_length=512)
    content: str = Field(min_length=1, max_length=1_000_000)
    # Free-form JSON values; Any is forced by JSON.
    metadata: dict[str, Any] = Field(default_factory=dict, max_length=MAX_METADATA_KEYS)

    @field_validator("content")
    @classmethod
    def _content_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("content must not be blank")
        return value


class DocumentUpsertResponse(BaseModel):
    status: UpsertStatus
    id: uuid.UUID
    source: str
    chunk_count: int
