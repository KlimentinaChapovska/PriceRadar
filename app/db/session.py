"""Database session factory and lifecycle management.

Usage (in services or CLI commands)::

    from app.db.session import get_session

    with get_session() as session:
        result = session.execute(select(Product)).scalars().all()
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.exceptions import DatabaseError
from app.db.base import Base
from app.logging import get_logger

log = get_logger("database")


def _build_engine(database_url: str, echo: bool = False) -> Engine:
    """Create and configure the SQLAlchemy engine."""
    connect_args: dict = {}

    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        # Ensure the parent directory exists for SQLite
        db_path = database_url.replace("sqlite:///", "")
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        database_url,
        echo=echo,
        connect_args=connect_args,
        pool_pre_ping=True,          # Detect stale connections
    )

    # Enable WAL mode and foreign keys for SQLite
    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.close()

    return engine


def _get_engine() -> Engine:
    settings = get_settings()
    return _build_engine(settings.database_url, echo=settings.database_echo)


# Lazy-initialised module-level engine and session factory
_engine: Engine | None = None
_SessionLocal: sessionmaker | None = None  # type: ignore[type-arg]


def _ensure_initialised() -> None:
    global _engine, _SessionLocal
    if _engine is None:
        _engine = _get_engine()
        _SessionLocal = sessionmaker(
            bind=_engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )
        log.debug("Database engine initialised: {url}", url=get_settings().database_url)


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Provide a transactional database session.

    Commits on clean exit, rolls back on any exception.
    """
    _ensure_initialised()
    assert _SessionLocal is not None  # guaranteed by _ensure_initialised
    session: Session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as exc:
        session.rollback()
        log.error("Session rolled back due to: {exc}", exc=exc)
        raise DatabaseError("Database session failed", detail=str(exc)) from exc
    finally:
        session.close()


def create_all_tables() -> None:
    """Create all tables defined in models.  Safe to call multiple times."""
    _ensure_initialised()
    assert _engine is not None
    # Import all models so SQLAlchemy knows about them
    import app.db.models  # noqa: F401
    Base.metadata.create_all(bind=_engine)
    log.info("Database tables created/verified.")


def drop_all_tables() -> None:
    """Drop all tables — DESTRUCTIVE, only for tests and dev resets."""
    _ensure_initialised()
    assert _engine is not None
    import app.db.models  # noqa: F401
    Base.metadata.drop_all(bind=_engine)
    log.warning("All database tables dropped.")


def health_check() -> bool:
    """Return True if the database is reachable."""
    try:
        _ensure_initialised()
        assert _engine is not None
        with _engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        log.error("Database health check failed: {exc}", exc=exc)
        return False
