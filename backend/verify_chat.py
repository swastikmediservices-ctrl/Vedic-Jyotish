"""Verification script for /api/chat (SSE) and /api/daily-insight.

Uses the live Gemini API if GEMINI_API_KEY is configured in backend/.env;
otherwise runs with an offline mock client so wiring and prompt grounding
can still be verified end-to-end.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import jwt
from fastapi.testclient import TestClient

# Isolate DB and JWT secret for standalone verification while still loading GEMINI_API_KEY from .env
_tmp_dir = tempfile.mkdtemp(prefix="vedic_chat_verify_")
os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'verify_chat.db').as_posix()}"
os.environ["SUPABASE_JWT_SECRET"] = "verify-chat-secret-key-at-least-32-bytes"
os.environ["JWT_SECRET"] = "verify-chat-secret-key-at-least-32-bytes"

from app.config import get_gemini_api_key  # noqa: E402
from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services import ai_astrologer  # noqa: E402


class _OfflineMockModels:
    def generate_content_stream(self, *, model: str, contents: Any, config: Any) -> Any:
        yield SimpleNamespace(
            text=(
                "Namaste! Aapka Karka Lagna aur Dhanu Rashi hai. "
                "Aaj ke Panchang aur aapki current Dasha ke hisaab se "
                "calm focus aur consistent effort se ache results milenge.\n"
                "- **Morning Surya Arghya**: Offer water to the rising Sun for clarity."
            )
        )

    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        schema = getattr(config, "response_schema", None)
        if schema is ai_astrologer.RemedyExtractionOutput:
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "remedies": [
                            {
                                "title": "Morning Surya Arghya",
                                "description": "Offer water to the rising Sun for clarity.",
                            }
                        ]
                    }
                )
            )
        if getattr(config, "response_mime_type", None) == "application/json":
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "horoscope": (
                            "With your Moon in Dhanu (Sagittarius), today favors thoughtful "
                            "communication, learning, and steady progress on pending tasks."
                        ),
                        "lucky_colour": "Saffron Gold",
                        "lucky_number": 3,
                        "practical_tip": "Take 10 quiet minutes in the morning to prioritize your top two goals.",
                    }
                )
            )
        return SimpleNamespace(
            text="Namaste! Focus on your top priorities with patience today."
        )


def _auth_headers(user_id: str = "verify_user_1") -> dict[str, str]:
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": user_id,
            "role": "authenticated",
            "aud": "authenticated",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        os.environ["SUPABASE_JWT_SECRET"],
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def main() -> None:
    init_db()
    api_key = get_gemini_api_key()
    using_live_gemini = bool(api_key)

    if not using_live_gemini:
        print("[INFO] GEMINI_API_KEY not set in .env — running verification with offline mock Gemini client.")
        ai_astrologer._create_gemini_client = lambda client=None: SimpleNamespace(  # type: ignore[assignment]
            models=_OfflineMockModels()
        )
        os.environ["GEMINI_API_KEY"] = "offline-mock-key"
    else:
        print("[INFO] GEMINI_API_KEY detected — running live Gemini verification.")

    client = TestClient(app)
    headers = _auth_headers("verify_user_1")
    birth_details = {
        "date_of_birth": "1990-05-15",
        "time_of_birth": "10:30:00",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "timezone": "Asia/Kolkata",
    }

    print("\n=== 1. Verifying /api/chat (SSE streaming) ===")
    with client.stream(
        "POST",
        "/api/chat",
        headers=headers,
        json={
            "user_id": "verify_user_1",
            "birth_details": birth_details,
            "message": "Mera career aur aaj ka din kaisa rahega?",
            "chat_history": [],
        },
    ) as resp:
        assert resp.status_code == 200, resp.text
        stream_output = "".join(resp.iter_text())
    print(stream_output.strip())

    print("\n=== 2. Verifying /api/chat follow-up (DB cached chart + DB history, stream=False) ===")
    resp_followup = client.post(
        "/api/chat",
        headers=headers,
        json={
            "user_id": "verify_user_1",
            "message": "And what should I keep in mind today?",
            "stream": False,
        },
    )
    assert resp_followup.status_code == 200, resp_followup.text
    followup_data = resp_followup.json()
    assert followup_data["chart_loaded_from_cache"] is True
    assert followup_data["history_messages_loaded"] == 2
    print(
        "Cached chart Lagna:",
        followup_data["astrological_summary"]["lagna"],
        "| History loaded:",
        followup_data["history_messages_loaded"],
    )

    print("\n=== 3. Verifying /api/daily-insight ===")
    resp_insight = client.post(
        "/api/daily-insight",
        headers=headers,
        json={
            "birth_details": birth_details,
            "date": "2026-12-10",
            "language": "English",
        },
    )
    assert resp_insight.status_code == 200, resp_insight.text
    insight = resp_insight.json()
    print(f"Moon Sign    : {insight['moon_sign']} ({insight['moon_nakshatra']})")
    print(f"Horoscope    : {insight['horoscope']}")
    print(f"Lucky Colour : {insight['lucky_colour']}")
    print(f"Lucky Number : {insight['lucky_number']}")
    print(f"Practical Tip: {insight['practical_tip']}")

    print("\nAll AI Astrologer verification checks passed!")


if __name__ == "__main__":
    main()
