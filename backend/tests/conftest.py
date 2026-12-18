"""Pytest fixtures for Shawn backend, AI, voice, payment, and portal integration tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SHAWN_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = SHAWN_ROOT / "backend"
for p in (str(BACKEND_ROOT), str(SHAWN_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ["SHAWN_ENVIRONMENT"] = "test"


@pytest.fixture(scope="session")
def test_db_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("shawn_db") / "test_shawn.db"


@pytest.fixture(scope="session")
def client(test_db_path: Path) -> TestClient:
    from app.core.database import Base, SessionLocal, reconfigure_database
    import app.models  # noqa: F401
    from app.main import app
    from app.seed import seed_sandbox_data

    reconfigure_database(f"sqlite:///{test_db_path.as_posix()}")
    from app.core import database as db_mod

    Base.metadata.create_all(bind=db_mod.engine)
    db = SessionLocal()
    try:
        seed_sandbox_data(db)
    finally:
        db.close()

    with TestClient(app) as tc:
        yield tc


def auth_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
