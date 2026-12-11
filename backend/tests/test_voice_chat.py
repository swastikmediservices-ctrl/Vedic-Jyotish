"""Tests for multilingual /api/voice-chat, /api/chat TTS/translation, and viseme mapping."""

from __future__ import annotations

import base64
import json
from types import SimpleNamespace
from typing import Any, Dict, List

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import ai_astrologer, tts_service
from tests.conftest import auth_headers

client = TestClient(app)

SAMPLE_BIRTH_DETAILS: Dict[str, Any] = {
    "date_of_birth": "1990-05-15",
    "time_of_birth": "10:30:00",
    "latitude": 28.6139,
    "longitude": 77.2090,
    "timezone": "Asia/Kolkata",
}


class _VoiceMockModels:
    def __init__(self) -> None:
        self.calls: List[Dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        schema = getattr(config, "response_schema", None)

        if schema is ai_astrologer.AudioTranscriptionOutput:
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "transcript": "मेरा करियर और वर्तमान दशा कैसी चल रही है?",
                        "detected_language": "hi-IN",
                    }
                )
            )
        if schema is ai_astrologer.RemedyExtractionOutput:
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "remedies": [
                            {
                                "title": "Surya Arghya",
                                "description": "Offer water to the rising Sun each morning.",
                            }
                        ]
                    }
                )
            )
        return SimpleNamespace(
            text=(
                "Greetings! With your Cancer Lagna and Rahu Mahadasha, focus on steady clarity. "
                "As a gentle remedy, try Surya Arghya each morning."
            )
        )


def test_elevenlabs_alignment_maps_to_visemes() -> None:
    """Verify ElevenLabs character timing alignment converts into deduplicated VisemeCues."""
    alignment = {
        "characters": ["H", "i", " ", "M", "a"],
        "character_start_times_seconds": [0.0, 0.08, 0.16, 0.24, 0.32],
        "character_end_times_seconds": [0.08, 0.16, 0.24, 0.32, 0.44],
    }
    visemes = tts_service.alignment_to_visemes(alignment)
    assert len(visemes) >= 4
    assert visemes[0]["offset_ms"] == 0
    assert any(v["mouth_shape"] == "closed_mbp" for v in visemes)
    assert any(v["mouth_shape"] == "open_aa" for v in visemes)
    assert visemes[-1]["mouth_shape"] == "rest"


def test_voice_chat_audio_transcribe_translate_and_tts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify /api/voice-chat transcribes Hindi audio, replies in en-US, and returns audio + visemes."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    mock_models = _VoiceMockModels()
    monkeypatch.setattr(
        ai_astrologer,
        "_create_gemini_client",
        lambda client=None: SimpleNamespace(models=mock_models),
    )

    fake_audio = base64.b64encode(b"FAKE_MP3_BYTES").decode("ascii")
    monkeypatch.setattr(
        ai_astrologer,
        "synthesize_speech_with_visemes",
        lambda text, output_language="en-US": tts_service.TTSResult(
            audio_base64=fake_audio,
            audio_mime_type="audio/mpeg",
            visemes=[
                {"offset_ms": 0, "viseme_id": 0, "mouth_shape": "rest"},
                {"offset_ms": 120, "viseme_id": 2, "mouth_shape": "open_aa"},
                {"offset_ms": 260, "viseme_id": 21, "mouth_shape": "closed_mbp"},
            ],
            provider="azure",
            tts_available=True,
        ),
    )

    headers = auth_headers("voice_user_1")
    resp = client.post(
        "/api/voice-chat",
        headers=headers,
        data={
            "user_id": "voice_user_1",
            "input_language": "hi-IN",
            "output_language": "en-US",
            "birth_details_json": json.dumps(SAMPLE_BIRTH_DETAILS),
            "include_tts": "true",
        },
        files={"audio_file": ("query.m4a", b"FAKE_M4A_AUDIO_BYTES", "audio/mp4")},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["user_transcript"] == "मेरा करियर और वर्तमान दशा कैसी चल रही है?"
    assert data["detected_input_language"] == "hi-IN"
    assert data["output_language"] == "en-US"
    assert data["tts_provider"] == "azure"
    assert data["tts_available"] is True
    assert data["audio_base64"] == fake_audio
    assert len(data["visemes"]) == 3
    assert data["visemes"][1]["mouth_shape"] == "open_aa"
    assert len(data["saved_remedies"]) == 1

    # Verify Gemini received multimodal audio Part in first call and strict output_language prompt in second
    assert len(mock_models.calls) >= 2
    stt_call = mock_models.calls[0]
    assert len(stt_call["contents"]) == 2
    chat_call = mock_models.calls[1]
    assert "en-US" in chat_call["config"].system_instruction
    assert "ASTROLOGICAL_CONTEXT_JSON" in chat_call["config"].system_instruction

    # Verify history persisted in DB
    hist_resp = client.get("/api/chat/history", headers=headers)
    assert hist_resp.status_code == 200
    msgs = hist_resp.json()
    assert len(msgs) == 2
    assert msgs[0]["content"] == "मेरा करियर और वर्तमान दशा कैसी चल रही है?"


def test_chat_endpoint_with_explicit_output_language_and_tts_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify /api/chat supports independent input/output languages and graceful TTS fallback."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("TTS_PROVIDER", "none")

    mock_models = _VoiceMockModels()
    monkeypatch.setattr(
        ai_astrologer,
        "_create_gemini_client",
        lambda client=None: SimpleNamespace(models=mock_models),
    )

    resp = client.post(
        "/api/chat",
        headers=auth_headers("lang_user_1"),
        json={
            "birth_details": SAMPLE_BIRTH_DETAILS,
            "message": "Mera career kaisa rahega?",
            "input_language": "hinglish",
            "output_language": "ja-JP",
            "include_tts": True,
            "stream": False,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["input_language"] == "hinglish"
    assert data["output_language"] == "ja-JP"
    assert data["tts_provider"] == "none"
    assert data["tts_available"] is False
    assert data["audio_base64"] is None
    assert "ja-JP" in mock_models.calls[0]["config"].system_instruction
