from sqlalchemy.orm import Session

from app import db


def test_engine_is_created_lazily_from_settings_and_cached() -> None:
    engine = db.get_engine()

    assert engine is db.get_engine()
    assert engine.url.drivername == "postgresql+psycopg"


def test_get_session_yields_a_session_and_closes_it(monkeypatch) -> None:
    closed: list[bool] = []
    monkeypatch.setattr(Session, "close", lambda self: closed.append(True))
    sessions = db.get_session()

    session = next(sessions)
    sessions.close()

    assert isinstance(session, Session)
    assert closed == [True]
