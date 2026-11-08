"""Database engine and session factory."""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings

connect_args: dict[str, object] = {}
engine_kwargs: dict[str, object] = {"pool_pre_ping": True, "future": True}
database_url = settings.resolved_database_url
if settings.is_sqlite:
    connect_args["check_same_thread"] = False
    if ":memory:" in database_url or database_url.endswith("sqlite://"):
        engine_kwargs["poolclass"] = StaticPool
    else:
        # Make sure the parent directory exists so a first run never fails.
        from pathlib import Path as _Path

        raw = database_url.split("sqlite:///", 1)[-1]
        if raw and not raw.startswith(":"):
            _Path(raw).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(database_url, connect_args=connect_args, **engine_kwargs)

if settings.is_sqlite:

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
