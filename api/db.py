"""SQLite via SQLModel. One file, created on startup if it is empty."""

from __future__ import annotations

import os

from sqlmodel import Session, SQLModel, create_engine, select

from models import Unit

_engine = None


def database_url() -> str:
    return os.environ.get("DATABASE_URL", "sqlite:///./peoplescale.db")


def engine():
    global _engine
    if _engine is None:
        _engine = create_engine(database_url(), connect_args={"check_same_thread": False})
    return _engine


def override_database(url: str) -> None:
    """Point the process at a different SQLite file. Used by tests."""
    global _engine
    os.environ["DATABASE_URL"] = url
    if _engine is not None:
        _engine.dispose()
    _engine = create_engine(url, connect_args={"check_same_thread": False})


def init_db() -> None:
    # Importing models registers the tables on SQLModel.metadata.
    import models  # noqa: F401

    SQLModel.metadata.create_all(engine())
    with Session(engine()) as session:
        if session.exec(select(Unit)).first() is None:
            from seed import seed

            seed(session)
            session.commit()


def rebuild() -> None:
    import models  # noqa: F401
    from seed import seed

    SQLModel.metadata.drop_all(engine())
    SQLModel.metadata.create_all(engine())
    with Session(engine()) as session:
        seed(session)
        session.commit()


def session() -> Session:
    return Session(engine())
