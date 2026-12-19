"""Real-Postgres fixtures: every test here skips unless RAG_SERVICE_TEST_DATABASE_URL is set.

The URL must point at a disposable database with pgvector available (pgvector/pgvector:pg16);
the schema is migrated with alembic upgrade head and the tables are truncated after each test.
"""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from alembic import command

ROOT = Path(__file__).resolve().parents[2]


def alembic_config(database_url: str) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    config.attributes["database_url"] = database_url
    return config


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("RAG_SERVICE_TEST_DATABASE_URL")
    if not url:
        pytest.skip("RAG_SERVICE_TEST_DATABASE_URL is not set")
    return url


@pytest.fixture(scope="session")
def engine(database_url: str) -> Iterator[Engine]:
    command.upgrade(alembic_config(database_url), "head")
    engine = create_engine(database_url)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(engine: Engine) -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE chunks, documents, collections"))
