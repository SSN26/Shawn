"""FastAPI main application entrypoint for the Shawn ($hawn) Intelligent AI Payments Platform."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Query, Response, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import inspect, text

from app.api.v1 import admin, ai_voice, auth, payments, portals
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.logging import configure_logging
import app.models  # noqa: F401
from app.seed import seed_sandbox_data


def _ensure_schema_columns() -> None:
    """Idempotently add backward-compatible columns (e.g. users.username) to existing SQLite DBs."""
    inspector = inspect(engine)
    if "users" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("users")}
        if "username" not in cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN username VARCHAR(64)"))
                conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_username ON users (username)"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging("DEBUG" if settings.debug else "INFO")
    Base.metadata.create_all(bind=engine)
    _ensure_schema_columns()
    if settings.environment in ("local", "uat") and settings.sandbox_mode:
        db = SessionLocal()
        try:
            seed_sandbox_data(db)
        finally:
            db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="$hawn — Intelligent AI Payments Platform API",
        version="1.0.0",
        description=(
            "Proprietary, self-hosted, voice-first AI payments infrastructure connecting schools, "
            "municipalities, utilities, businesses, and licensed payment providers. Zero OpenAI dependencies."
        ),
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router, prefix=settings.api_v1_prefix)
    app.include_router(payments.router, prefix=settings.api_v1_prefix)
    app.include_router(ai_voice.router, prefix=settings.api_v1_prefix)
    app.include_router(portals.router, prefix=settings.api_v1_prefix)
    app.include_router(admin.router, prefix=settings.api_v1_prefix)

    @app.get("/health", tags=["Infrastructure"])
    def health_check() -> dict:
        return {
            "status": "healthy",
            "service": "shawn-api",
            "display_name": "$hawn",
            "environment": settings.environment,
            "sandbox_mode": settings.sandbox_mode,
            "openai_dependency": False,
        }

    @app.get("/metrics", tags=["Infrastructure"])
    def prometheus_metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.websocket("/ws/voice")
    async def ws_voice(websocket: WebSocket, token: str = Query(...)) -> None:
        await ai_voice.websocket_voice_handler(websocket, token)

    @app.websocket("/ws/assistant")
    async def ws_assistant(websocket: WebSocket, token: str = Query(...)) -> None:
        await ai_voice.websocket_voice_handler(websocket, token)

    return app


app = create_app()
