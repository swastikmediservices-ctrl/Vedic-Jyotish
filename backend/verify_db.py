"""Standalone verification script for DB CRUD, JWT auth, Kundli caching, and chat memory."""

from __future__ import annotations

import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import json

import jwt
from fastapi.testclient import TestClient

# Configure an isolated temporary SQLite DB and JWT secret before importing app
_tmp_dir = tempfile.mkdtemp(prefix="vedic_verify_")
_db_file = Path(_tmp_dir) / "verify.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file.as_posix()}"
os.environ["SUPABASE_JWT_SECRET"] = "verify-local-jwt-secret-key-32-bytes"
os.environ["JWT_SECRET"] = "verify-local-jwt-secret-key-32-bytes"
os.environ.setdefault("GEMINI_API_KEY", "offline-verify-key")

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import ai_astrologer  # noqa: E402


def _make_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": user_id,
            "email": f"{user_id}@example.com",
            "name": "Demo Seeker",
            "role": "authenticated",
            "aud": "authenticated",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        os.environ["SUPABASE_JWT_SECRET"],
        algorithm="HS256",
    )


def main() -> None:
    init_db()
    client = TestClient(app)
    token = _make_token("seeker_108")
    headers = {"Authorization": f"Bearer {token}"}

    print("=== 1. Verifying JWT Auth Protection ===")
    unauth = client.post("/api/kundli", json={})
    assert unauth.status_code == 401, f"Expected 401, got {unauth.status_code}"
    print("Unauthenticated /api/kundli properly rejected with 401.")

    print("\n=== 2. Verifying /api/kundli DB Caching ===")
    bd = {
        "date_of_birth": "1990-05-15",
        "time_of_birth": "10:30:00",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "timezone": "Asia/Kolkata",
    }
    r1 = client.post("/api/kundli", headers=headers, json=bd)
    assert r1.status_code == 200, r1.text
    assert r1.json()["metadata"]["cached"] is False

    r2 = client.post("/api/kundli", headers=headers, json=bd)
    assert r2.status_code == 200, r2.text
    assert r2.json()["metadata"]["cached"] is True
    print("First call cached=False, second call cached=True (loaded from users.cached_kundli_json).")

    print("\n=== 3. Verifying /api/chat Persistent Memory & Remedy Extraction ===")
    if os.environ.get("GEMINI_API_KEY") == "offline-verify-key":
        class _MockModels:
            def generate_content(self, *, model: str, contents: object, config: object) -> object:
                if getattr(config, "response_schema", None) is ai_astrologer.RemedyExtractionOutput:
                    return SimpleNamespace(
                        text=json.dumps(
                            {
                                "remedies": [
                                    {
                                        "title": "Morning Surya Arghya",
                                        "description": "Offer water to the rising Sun for confidence and clarity.",
                                    }
                                ]
                            }
                        )
                    )
                return SimpleNamespace(
                    text=(
                        "Namaste! Your Karka Lagna and current Sun Antardasha support steady growth.\n"
                        "- **Morning Surya Arghya**: Offer water to the rising Sun for confidence and clarity."
                    )
                )

        ai_astrologer._create_gemini_client = lambda client=None: SimpleNamespace(  # type: ignore[assignment]
            models=_MockModels()
        )

    c1 = client.post(
        "/api/chat",
        headers=headers,
        json={"message": "Any simple remedies for focus?", "stream": False},
    )
    assert c1.status_code == 200, c1.text
    c1_data = c1.json()
    assert c1_data["chart_loaded_from_cache"] is True
    assert len(c1_data["saved_remedies"]) >= 1
    print("Chat #1 saved remedies:", [r["title"] for r in c1_data["saved_remedies"]])

    c2 = client.post(
        "/api/chat",
        headers=headers,
        json={"message": "Thanks! Remind me what we discussed.", "stream": False},
    )
    assert c2.status_code == 200, c2.text
    assert c2.json()["history_messages_loaded"] == 2
    print("Chat #2 loaded history_messages_loaded =", c2.json()["history_messages_loaded"])

    remedy_id = c1_data["saved_remedies"][0]["id"]
    patched = client.patch(
        f"/api/remedies/{remedy_id}",
        headers=headers,
        json={"is_completed": True},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["is_completed"] is True
    print(f"Remedy #{remedy_id} marked completed via PATCH /api/remedies/{remedy_id}.")

    hist = client.get("/api/chat/history", headers=headers)
    assert hist.status_code == 200
    print(f"Total persisted chat messages: {len(hist.json())}")
    print("\nAll DB, JWT Auth, Caching, Memory, and Remedy checks passed!")


if __name__ == "__main__":
    main()
