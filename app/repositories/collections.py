"""Persistence of collections."""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import CollectionExistsError
from app.models.collection import Collection


class CollectionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_name(self, name: str) -> Collection | None:
        return self._session.scalars(select(Collection).where(Collection.name == name)).one_or_none()

    def list(self, offset: int, limit: int) -> tuple[list[Collection], int]:
        total = self._session.scalar(select(func.count()).select_from(Collection)) or 0
        rows = self._session.scalars(select(Collection).order_by(Collection.name).offset(offset).limit(limit)).all()
        return list(rows), total

    def create(self, name: str, description: str | None, embedding_model: str, embedding_dim: int) -> Collection:
        collection = Collection(
            name=name, description=description, embedding_model=embedding_model, embedding_dim=embedding_dim
        )
        self._session.add(collection)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise CollectionExistsError(f"Collection '{name}' already exists") from exc
        self._session.refresh(collection)
        return collection

    def delete(self, collection: Collection) -> None:
        """Deletes the collection; the database cascades to its documents and chunks."""
        self._session.delete(collection)
        self._session.commit()
