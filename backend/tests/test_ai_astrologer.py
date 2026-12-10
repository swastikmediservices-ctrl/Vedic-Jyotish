"""Tests for AI Vedic Astrologer chat (/api/chat) and /api/daily-insight."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import ai_astrologer

client = TestClient(app)

SAMPLE_BIRTH_DETAILS: Dict[str, Any] = {
    "date_of_birth": "1990-05-15",
    "time_of_birth": "10:30:00",
    "latitude": 28.6139,
    "longitude": 77.2090,
    "timezone": "Asia/Kolkata",
}


class _FakeModels:
    """Mock Gemini client.models recording calls for assertion."""

    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []

    def generate_content_stream(self, *, model: str, contents: Any, config: Any) -> Any:
        self.calls.append({"mode": "stream", "model": model, "contents": contents, "config": config})
        yield SimpleNamespace(text="Namaste! ")
        yield SimpleNamespace(text="Aapka Karka Lagna hai aur ")
        yield SimpleNamespace(text="Moon Dhanu Rashi mein sthit hai.")

    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        self.calls.append({"mode": "sync", "model": model, "contents": contents, "config": config})
        if getattr(config, "response_mime_type", None) == "application/json":
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "horoscope": (
                            "With your Moon in Dhanu (Sagittarius), today invites calm focus "
                            "and steady optimism in conversations and planning."
                        ),
                        "lucky_colour": "Saffron Yellow",
                        "lucky_number": 3,
                        "practical_tip": "Prioritize one meaningful task before noon and avoid rushing decisions.",
                    }
                )
            )
        return SimpleNamespace(
            text="Namaste! Based on your Karka Lagna and current Dasha, focus on steady progress."
        )


class _FakeGeminiClient:
    def __init__(self) -> None:
        self.models = _FakeModels()


@pytest.fixture(autouse=True)
def _reset_cache() -> None:
    ai_astrologer.chart_cache.clear()


def test_chat_requires_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """When GEMINI_API_KEY is missing, /api/chat returns HTTP 503 cleanly."""
    monkeypatch.setenv("GEMINI_API_KEY", "")
    resp = client.post(
        "/api/chat",
        json={
            "user_id": "u_no_key",
            "birth_details": SAMPLE_BIRTH_DETAILS,
            "message": "How is my career looking?",
        },
    )
    assert resp.status_code == 503
    assert "GEMINI_API_KEY" in resp.json()["detail"]


def test_chat_requires_birth_details_on_first_call(monkeypatch: pytest.MonkeyPatch) -> None:
    """When no cached chart exists for user_id and birth_details is omitted, return HTTP 400."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    resp = client.post(
        "/api/chat",
        json={
            "user_id": "unknown_user",
            "message": "Mera career kaisa rahega?",
        },
    )
    assert resp.status_code == 400
    assert "birth_details" in resp.json()["detail"]


def test_chat_sse_streaming_and_prompt_grounding(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify SSE streaming, system prompt chart/panchang injection, and chart caching."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    fake_client = _FakeGeminiClient()
    monkeypatch.setattr(ai_astrologer, "_create_gemini_client", lambda client=None: fake_client)

    with client.stream(
        "POST",
        "/api/chat",
        json={
            "user_id": "user_123",
            "birth_details": SAMPLE_BIRTH_DETAILS,
            "message": "Mera career aur current dasha kaisa chal raha hai?",
            "chat_history": [
                {"role": "user", "content": "Namaste"},
                {"role": "assistant", "content": "Namaste! Kaise madad kar sakta hoon?"},
            ],
        },
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]
        body = "".join(resp.iter_text())

    assert "event: metadata" in body
    assert "event: delta" in body
    assert "event: done" in body
    assert "Namaste! Aapka Karka Lagna hai aur Moon Dhanu Rashi mein sthit hai." in body

    # Inspect the system instruction injected into Gemini
    assert len(fake_client.models.calls) == 1
    call = fake_client.models.calls[0]
    sys_prompt = call["config"].system_instruction
    assert "ASTROLOGICAL_CONTEXT_JSON" in sys_prompt
    assert "Karka" in sys_prompt
    assert "Dhanu" in sys_prompt
    assert "todays_panchang" in sys_prompt
    assert "vimshottari_dasha" in sys_prompt
    assert "Hinglish" in sys_prompt
    assert "NO FEAR-MONGERING" in sys_prompt

    # Verify chat_history roles mapped properly (assistant -> model) + latest user message
    contents = call["contents"]
    assert [c.role for c in contents] == ["user", "model", "user"]

    # Follow-up call omitting birth_details should load Kundli from cache
    follow_up = client.post(
        "/api/chat",
        json={
            "user_id": "user_123",
            "message": "What should I focus on today?",
            "stream": False,
        },
    )
    assert follow_up.status_code == 200
    data = follow_up.json()
    assert data["chart_loaded_from_cache"] is True
    assert data["astrological_summary"]["lagna"] == "Karka"
    assert "Karka Lagna" in data["reply"]


def test_daily_insight_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify /api/daily-insight grounds output in Moon sign and Panchang and returns structured fields."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    fake_client = _FakeGeminiClient()
    monkeypatch.setattr(ai_astrologer, "_create_gemini_client", lambda client=None: fake_client)

    resp = client.post(
        "/api/daily-insight",
        json={
            "birth_details": SAMPLE_BIRTH_DETAILS,
            "date": "2026-12-10",
            "language": "English",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["date"] == "2026-12-10"
    assert data["moon_sign"] == "Dhanu (Sagittarius)"
    assert "Uttara Ashadha" in data["moon_nakshatra"]
    assert data["lucky_colour"] == "Saffron Yellow"
    assert data["lucky_number"] == 3
    assert len(data["horoscope"]) > 10
    assert "tithi" in data["panchang_summary"]
    assert "nakshatra" in data["panchang_summary"]
