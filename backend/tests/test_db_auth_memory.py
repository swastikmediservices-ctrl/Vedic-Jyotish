"""Tests for Alembic migrations, Supabase/Firebase JWT auth, DB Kundli caching, chat memory, and remedies."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List

import jwt
import pytest
from alembic import command
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.core import auth as auth_module
from app.core.auth import AuthenticatedUser
from app.db.database import create_db_engine, get_session_factory
from app.db.models import ChatMessage, Remedy, User
from app.db.repository import (
    ensure_user,
    get_recent_chat_messages,
    save_chat_message,
)
from app.main import app
from app.services import ai_astrologer
from tests.conftest import TEST_JWT_SECRET, auth_headers, make_hs256_token

client = TestClient(app)

SAMPLE_BIRTH_DETAILS: Dict[str, Any] = {
    "date_of_birth": "1990-05-15",
    "time_of_birth": "10:30:00",
    "latitude": 28.6139,
    "longitude": 77.2090,
    "timezone": "Asia/Kolkata",
}


def test_alembic_upgrade_head_creates_schema(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify Alembic migration 0001 creates users, chat_messages, and remedies tables cleanly."""
    alembic_db = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{alembic_db.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    backend_dir = Path(__file__).resolve().parent.parent
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(cfg, "head")

    engine = create_db_engine(db_url)
    tables = set(inspect(engine).get_table_names())
    assert {"users", "chat_messages", "remedies", "alembic_version"}.issubset(tables)

    user_cols = {c["name"] for c in inspect(engine).get_columns("users")}
    assert {
        "id",
        "name",
        "phone",
        "email",
        "dob",
        "tob",
        "latitude",
        "longitude",
        "timezone_offset",
        "cached_kundli_json",
        "created_at",
    }.issubset(user_cols)


def test_jwt_middleware_blocks_unauthenticated_and_invalid_tokens() -> None:
    """All /api/* endpoints require valid Bearer JWT; /health remains public."""
    assert client.get("/health").status_code == 200

    endpoints = [
        ("POST", "/api/kundli", SAMPLE_BIRTH_DETAILS),
        (
            "POST",
            "/api/panchang",
            {"date": "2026-12-10", "latitude": 28.6139, "longitude": 77.2090},
        ),
        ("POST", "/api/matchmaking", {"bride": SAMPLE_BIRTH_DETAILS, "groom": SAMPLE_BIRTH_DETAILS}),
        ("POST", "/api/chat", {"message": "Hi"}),
        ("GET", "/api/chat/history", None),
        ("GET", "/api/remedies", None),
        ("POST", "/api/daily-insight", {"birth_details": SAMPLE_BIRTH_DETAILS}),
    ]

    for method, url, payload in endpoints:
        resp = client.request(method, url, json=payload)
        assert resp.status_code == 401, f"Expected 401 on {method} {url}, got {resp.status_code}"

    # Expired token -> 401
    expired = make_hs256_token(expired=True)
    resp_exp = client.post(
        "/api/kundli",
        headers={"Authorization": f"Bearer {expired}"},
        json=SAMPLE_BIRTH_DETAILS,
    )
    assert resp_exp.status_code == 401

    # Tampered signature -> 401
    bad_sig = make_hs256_token(secret="wrong-secret-key-at-least-32-bytes")
    resp_bad = client.post(
        "/api/kundli",
        headers={"Authorization": f"Bearer {bad_sig}"},
        json=SAMPLE_BIRTH_DETAILS,
    )
    assert resp_bad.status_code == 401


def test_firebase_rs256_jwt_verification(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify RS256 Firebase Auth ID tokens work cleanly with JWKS verification."""
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()

    project_id = "vedic-jyotish-demo"
    monkeypatch.setenv("FIREBASE_PROJECT_ID", project_id)
    monkeypatch.delenv("SUPABASE_URL", raising=False)

    fake_jwk_client = SimpleNamespace(
        get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=public_key)
    )
    monkeypatch.setattr(auth_module, "_get_jwk_client", lambda _url: fake_jwk_client)

    now = datetime.now(timezone.utc)
    firebase_token = jwt.encode(
        {
            "sub": "firebase-uid-999",
            "user_id": "firebase-uid-999",
            "email": "bhakta@firebase.test",
            "phone_number": "+919876543210",
            "name": "Aarav Sharma",
            "aud": project_id,
            "iss": f"https://securetoken.google.com/{project_id}",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "firebase-key-1"},
    )

    resp = client.post(
        "/api/kundli",
        headers={"Authorization": f"Bearer {firebase_token}"},
        json=SAMPLE_BIRTH_DETAILS,
    )
    assert resp.status_code == 200

    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        user = db.get(User, "firebase-uid-999")
        assert user is not None
        assert user.email == "bhakta@firebase.test"
        assert user.phone == "+919876543210"
        assert user.name == "Aarav Sharma"
        assert user.cached_kundli_json is not None


def test_kundli_db_caching_avoids_recalculation(monkeypatch: pytest.MonkeyPatch) -> None:
    """First /api/kundli computes & caches JSON in users table; second call serves from DB cache."""
    from app.db import repository as repo_module

    call_count = 0
    original_generate = repo_module.generate_kundli

    def counting_generate(*args: Any, **kwargs: Any) -> Dict[str, Any]:
        nonlocal call_count
        call_count += 1
        return original_generate(*args, **kwargs)

    monkeypatch.setattr(repo_module, "generate_kundli", counting_generate)

    headers = auth_headers("cache-user-1")

    r1 = client.post("/api/kundli", headers=headers, json=SAMPLE_BIRTH_DETAILS)
    assert r1.status_code == 200
    assert r1.json()["metadata"]["cached"] is False
    assert call_count == 1

    # Second identical call must hit DB cache without calling generate_kundli
    r2 = client.post("/api/kundli", headers=headers, json=SAMPLE_BIRTH_DETAILS)
    assert r2.status_code == 200
    assert r2.json()["metadata"]["cached"] is True
    assert r2.json()["lagna"] == r1.json()["lagna"]
    assert call_count == 1

    # Different birth details must recompute and update cache
    modified = dict(SAMPLE_BIRTH_DETAILS, time_of_birth="18:45:00")
    r3 = client.post("/api/kundli", headers=headers, json=modified)
    assert r3.status_code == 200
    assert r3.json()["metadata"]["cached"] is False
    assert call_count == 2


def test_chat_loads_last_10_messages_and_saves_remedies(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify /api/chat loads only the last 10 DB messages, persists new turns, and saves remedies."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    user_id = "memory-user-1"
    headers = auth_headers(user_id)

    # Seed user + 12 historical messages directly in DB
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        ensure_user(db, AuthenticatedUser(id=user_id, email="mem@test.com", name="Mem User"))
        for i in range(1, 13):
            role = "user" if i % 2 == 1 else "assistant"
            save_chat_message(db, user_id=user_id, role=role, content=f"Historical message #{i}")

        recent = get_recent_chat_messages(db, user_id=user_id, limit=10)
        assert [m.content for m in recent] == [f"Historical message #{i}" for i in range(3, 13)]

    recorded_contents: List[Any] = []

    class _MemoryMockModels:
        def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
            if getattr(config, "response_schema", None) is ai_astrologer.RemedyExtractionOutput:
                return SimpleNamespace(
                    text=json.dumps(
                        {
                            "remedies": [
                                {
                                    "title": "Gayatri Mantra Japa",
                                    "description": "Chant Gayatri Mantra 11 times every morning for mental peace.",
                                },
                                {
                                    "title": "Thursday Yellow Donation",
                                    "description": "Donate yellow lentils or bananas on Thursdays with gratitude.",
                                },
                            ]
                        }
                    )
                )
            recorded_contents.append(contents)
            return SimpleNamespace(
                text=(
                    "Namaste! Here are two gentle Vedic remedies for balance:\n"
                    "- **Gayatri Mantra Japa**: Chant Gayatri Mantra 11 times every morning for mental peace.\n"
                    "- **Thursday Yellow Donation**: Donate yellow lentils or bananas on Thursdays with gratitude."
                )
            )

    monkeypatch.setattr(
        ai_astrologer,
        "_create_gemini_client",
        lambda client=None: SimpleNamespace(models=_MemoryMockModels()),
    )

    resp = client.post(
        "/api/chat",
        headers=headers,
        json={
            "birth_details": SAMPLE_BIRTH_DETAILS,
            "message": "Please suggest calm practical remedies for mental peace.",
            "stream": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["history_messages_loaded"] == 10
    assert len(data["saved_remedies"]) == 2

    # Gemini received last 10 historical messages + 1 new user message = 11 turns
    sent_texts = [c.parts[0].text for c in recorded_contents[0]]
    assert len(sent_texts) == 11
    assert sent_texts[0] == "Historical message #3"
    assert sent_texts[-2] == "Historical message #12"
    assert sent_texts[-1] == "Please suggest calm practical remedies for mental peace."

    # Verify DB now holds 14 messages (12 historical + 1 user + 1 assistant) and 2 remedies
    with SessionLocal() as db:
        all_msgs = db.query(ChatMessage).filter(ChatMessage.user_id == user_id).order_by(ChatMessage.id).all()
        assert len(all_msgs) == 14
        assert all_msgs[-2].role == "user"
        assert all_msgs[-1].role == "assistant"

        remedies = db.query(Remedy).filter(Remedy.user_id == user_id).all()
        assert len(remedies) == 2

    # Verify /api/chat/history and /api/remedies PATCH CRUD
    hist_resp = client.get("/api/chat/history", headers=headers, params={"limit": 5})
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()) == 5

    remedy_id = data["saved_remedies"][0]["id"]
    patch_resp = client.patch(
        f"/api/remedies/{remedy_id}",
        headers=headers,
        json={"is_completed": True},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["is_completed"] is True

    # Cross-user access attempt in /api/chat returns 403 Forbidden
    forbidden = client.post(
        "/api/chat",
        headers=headers,
        json={"user_id": "another-user", "message": "Hello", "stream": False},
    )
    assert forbidden.status_code == 403
