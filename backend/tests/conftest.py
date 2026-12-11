"""Shared pytest fixtures for isolated test DB and JWT auth tokens."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict

import jwt
import pytest

from app.db.database import init_db

TEST_JWT_SECRET = "test-super-secret-jwt-key-32bytes-min"


def make_hs256_token(
    user_id: str = "test-user-1",
    email: str = "test@example.com",
    name: str = "Test User",
    secret: str = TEST_JWT_SECRET,
    expired: bool = False,
    provider_iss: str = "https://example.supabase.co/auth/v1",
) -> str:
    now = datetime.now(timezone.utc)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(hours=1)
    payload = {
        "sub": user_id,
        "email": email,
        "role": "authenticated",
        "aud": "authenticated",
        "iss": provider_iss,
        "user_metadata": {"full_name": name},
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def auth_headers(user_id: str = "test-user-1") -> Dict[str, str]:
    token = make_hs256_token(user_id=user_id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def _isolated_test_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Use an isolated per-test SQLite DB and deterministic JWT secret."""
    db_path = tmp_path / "test_vedic.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_SECRET", TEST_JWT_SECRET)
    init_db()
