"""SQLAlchemy engine and session management for PostgreSQL (Supabase/local) and SQLite."""

from __future__ import annotations

from typing import Dict, Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_database_url


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


def normalize_database_url(url: str) -> str:
    """Normalize PostgreSQL connection strings to use the psycopg v3 driver."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


_ENGINE_CACHE: Dict[str, Engine] = {}


def create_db_engine(database_url: Optional[str] = None) -> Engine:
    """Create (or return cached) SQLAlchemy Engine for the given database URL."""
    raw_url = database_url or get_database_url()
    url = normalize_database_url(raw_url)

    if url in _ENGINE_CACHE:
        return _ENGINE_CACHE[url]

    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args=connect_args,
    )

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _enable_sqlite_fks(dbapi_conn: object, _conn_record: object) -> None:
            cursor = dbapi_conn.cursor()  # type: ignore[attr-defined]
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    _ENGINE_CACHE[url] = engine
    return engine


def get_session_factory(database_url: Optional[str] = None) -> sessionmaker[Session]:
    """Return a sessionmaker bound to the active database engine."""
    engine = create_db_engine(database_url)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db(database_url: Optional[str] = None) -> None:
    """Create tables if they do not exist (primarily for tests or quick local bootstrap)."""
    from app.db import models  # noqa: F401

    engine = create_db_engine(database_url)
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    SessionLocal = get_session_factory()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
