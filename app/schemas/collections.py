"""Request and response models of /v1/collections."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

COLLECTION_NAME_PATTERN = r"^[a-z0-9][a-z0-9-]{0,62}$"


class CollectionCreate(BaseModel):
    name: str = Field(pattern=COLLECTION_NAME_PATTERN, examples=["factory-lessons"])
    description: str | None = Field(default=None, max_length=1000)


class CollectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    description: str | None
    embedding_model: str
    embedding_dim: int
    created_at: datetime
