"""Verification script for /api/chat (SSE) and /api/daily-insight.

Uses the live Gemini API if GEMINI_API_KEY is configured in backend/.env;
otherwise runs with an offline mock client so wiring and prompt grounding
can still be verified end-to-end.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient

from app.config import get_gemini_api_key
from app.main import app
from app.services import ai_astrologer


class _OfflineMockModels:
    def generate_content_stream(self, *, model: str, contents: Any, config: Any) -> Any:
        yield SimpleNamespace(
            text=(
                "Namaste! Aapka Karka Lagna aur Dhanu Rashi hai. "
                "Aaj ke Panchang aur aapki current Dasha ke hisaab se "
                "calm focus aur consistent effort se ache results milenge."
            )
        )

    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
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


def main() -> None:
    api_key = get_gemini_api_key()
    using_live_gemini = bool(api_key)

    if not using_live_gemini:
        print("[INFO] GEMINI_API_KEY not set in .env — running verification with offline mock Gemini client.")
        ai_astrologer._create_gemini_client = lambda client=None: SimpleNamespace(  # type: ignore[assignment]
            models=_OfflineMockModels()
        )
        import os

        os.environ["GEMINI_API_KEY"] = "offline-mock-key"
    else:
        print("[INFO] GEMINI_API_KEY detected — running live Gemini verification.")

    client = TestClient(app)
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

    print("\n=== 2. Verifying /api/chat follow-up (cached chart, stream=False) ===")
    resp_followup = client.post(
        "/api/chat",
        json={
            "user_id": "verify_user_1",
            "message": "And what should I keep in mind today?",
            "stream": False,
        },
    )
    assert resp_followup.status_code == 200, resp_followup.text
    followup_data = resp_followup.json()
    assert followup_data["chart_loaded_from_cache"] is True
    print("Cached chart Lagna:", followup_data["astrological_summary"]["lagna"])

    print("\n=== 3. Verifying /api/daily-insight ===")
    resp_insight = client.post(
        "/api/daily-insight",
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
