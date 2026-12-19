"""Database plumbing: the declarative Base, a lazily created engine and the session dependency."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Base class of every ORM model."""


@lru_cache
def get_engine() -> Engine:
    """The engine for Settings.database_url, created on first use (creating it doesn't connect)."""
    return create_engine(get_settings().database_url, pool_pre_ping=True)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request, closed afterwards. Repositories commit."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()
