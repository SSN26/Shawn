"""SQLAlchemy 2.0 database engine, session management, and financial decimal helpers."""

from __future__ import annotations

from collections.abc import Generator
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


MONEY_QUANT = Decimal("0.01")
RATE_QUANT = Decimal("0.0001")


def to_money(value: Decimal | str | int) -> Decimal:
    """Convert a non-float monetary input into Decimal quantized to 2 decimal places."""
    if isinstance(value, float):
        raise TypeError("Floating-point values are prohibited in monetary calculations; use Decimal or str.")
    return Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


class Base(DeclarativeBase):
    """Declarative base for all Shawn PostgreSQL/SQLAlchemy models."""


def _build_engine(database_url: str, echo: bool = False):
    connect_args: dict[str, Any] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(
        database_url,
        echo=echo,
        pool_pre_ping=True,
        connect_args=connect_args,
    )
    if database_url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return engine


_settings = get_settings()
engine = _build_engine(_settings.database_url, echo=_settings.database_echo)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def reconfigure_database(database_url: str) -> None:
    """Rebind global engine and existing sessionmaker (used by test harness and migrations)."""
    global engine
    engine.dispose()
    engine = _build_engine(database_url, echo=False)
    SessionLocal.configure(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a transactional SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
