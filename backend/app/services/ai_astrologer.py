"""AI Vedic Astrologer service powered by Google Gemini (google-genai SDK)."""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, Iterator, List, Optional, Tuple
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types
from pydantic import BaseModel, Field

from app.config import get_gemini_api_key, get_gemini_model
from app.core.kundli import generate_kundli
from app.core.panchang import generate_panchang


class GeminiNotConfiguredError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing from environment/.env."""


class MissingBirthDetailsError(ValueError):
    """Raised when a user has no cached Kundli and no birth_details were supplied."""


class DailyInsightLLMOutput(BaseModel):
    """Structured schema enforced on Gemini for /api/daily-insight."""

    horoscope: str = Field(
        ...,
        description="Short, warm, practical daily horoscope (2-4 sentences) grounded in Moon sign and Panchang.",
    )
    lucky_colour: str = Field(..., description="Single auspicious/harmonious lucky colour for the day.")
    lucky_number: int = Field(..., ge=1, le=99, description="Single lucky number for the day.")
    practical_tip: str = Field(
        ...,
        description="One grounded, actionable focus tip for the day without superstition or fear-mongering.",
    )


class ChartCache:
    """Thread-safe in-memory cache storing each user's computed Kundli."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._store: Dict[str, Tuple[str, Dict[str, Any], Dict[str, Any]]] = {}

    @staticmethod
    def _fingerprint(birth_details: Dict[str, Any]) -> str:
        serialized = json.dumps(birth_details, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    def get_or_compute(
        self,
        user_id: str,
        birth_details: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any], bool]:
        """Return (kundli, birth_details_dict, loaded_from_cache)."""
        with self._lock:
            existing = self._store.get(user_id)
            if birth_details is None:
                if existing is None:
                    raise MissingBirthDetailsError(
                        f"No cached Kundli found for user_id '{user_id}'. Please provide birth_details."
                    )
                _, cached_kundli, cached_bd = existing
                return cached_kundli, cached_bd, True

            fp = self._fingerprint(birth_details)
            if existing is not None and existing[0] == fp:
                _, cached_kundli, cached_bd = existing
                return cached_kundli, cached_bd, True

            kundli = generate_kundli(
                birth_date=birth_details["date_of_birth"],
                birth_time=birth_details["time_of_birth"],
                latitude=birth_details["latitude"],
                longitude=birth_details["longitude"],
                timezone_name=birth_details.get("timezone"),
                timezone_offset=birth_details.get("timezone_offset"),
            )
            self._store[user_id] = (fp, kundli, dict(birth_details))
            return kundli, dict(birth_details), False

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


chart_cache = ChartCache()


def _resolve_today_date(
    timezone_name: Optional[str],
    timezone_offset: Optional[float],
    target_date: Optional[date] = None,
) -> date:
    if target_date is not None:
        return target_date
    if timezone_name:
        return datetime.now(ZoneInfo(timezone_name)).date()
    offset = 0.0 if timezone_offset is None else float(timezone_offset)
    return datetime.now(timezone(timedelta(hours=offset))).date()


def build_astrological_context(
    kundli: Dict[str, Any],
    panchang: Dict[str, Any],
) -> Dict[str, Any]:
    """Build a compact, strictly structured JSON summary of Kundli + Panchang for LLM grounding."""
    dasha = kundli["vimshottari_dasha"]
    return {
        "ayanamsa": kundli["metadata"]["ayanamsa"],
        "lagna": {
            "rashi_sanskrit": kundli["lagna"]["rashi"]["sanskrit"],
            "rashi_english": kundli["lagna"]["rashi"]["english"],
            "lord": kundli["lagna"]["rashi"]["lord"],
            "degree_in_rashi": kundli["lagna"]["rashi"]["degree_in_rashi_dms"],
            "nakshatra": kundli["lagna"]["nakshatra"]["name"],
            "pada": kundli["lagna"]["nakshatra"]["pada"],
        },
        "houses": [
            {
                "house": h["house_number"],
                "rashi": h["rashi"]["sanskrit"],
                "english": h["rashi"]["english"],
                "lord": h["rashi"]["lord"],
                "planets": h["planets"],
            }
            for h in kundli["houses"]
        ],
        "planets": [
            {
                "name": p["name"],
                "house": p["house"],
                "rashi": p["rashi"]["sanskrit"],
                "rashi_english": p["rashi"]["english"],
                "degree_in_rashi": p["rashi"]["degree_in_rashi_dms"],
                "nakshatra": p["nakshatra"]["name"],
                "pada": p["nakshatra"]["pada"],
                "is_retrograde": p["is_retrograde"],
            }
            for p in kundli["planets"]
        ],
        "vimshottari_dasha": {
            "birth_nakshatra": dasha["birth_nakshatra"],
            "balance_at_birth": dasha["balance_at_birth"],
            "current_mahadasha": dasha["current_mahadasha"],
            "current_antardasha": dasha["current_antardasha"],
            "mahadasha_timeline": [
                {
                    "lord": m["lord"],
                    "start_date": m["start_date"],
                    "end_date": m["end_date"],
                }
                for m in dasha["mahadashas"]
            ],
        },
        "todays_panchang": {
            "date": panchang["metadata"]["date"],
            "vara": panchang["vara"],
            "tithi": panchang["tithi"],
            "nakshatra": panchang["nakshatra"],
            "yoga": panchang["yoga"],
            "karana": panchang["karana"],
            "sunrise": panchang["metadata"]["sunrise"],
            "sunset": panchang["metadata"]["sunset"],
        },
    }


def build_system_prompt(astro_context: Dict[str, Any]) -> str:
    """Construct the persona and strictly chart-grounded System Prompt."""
    context_json = json.dumps(astro_context, indent=2, ensure_ascii=False)
    return (
        "You are Jyotish Mitra, a warm, empathetic, and practical Vedic astrologer (Jyotishi).\n\n"
        "CORE PRINCIPLES:\n"
        "1. STRICT CHART GROUNDING: Every astrological observation you make (Lagna, house placements, "
        "planetary Rashis, Nakshatras, retrograde status, current Vimshottari Mahadasha/Antardasha, and "
        "today's Panchang) MUST come strictly from the verified JSON below. Never invent, guess, or "
        "contradict any placement in this JSON.\n"
        "2. LANGUAGE MIRRORING: Automatically detect the language and script of the user's latest message "
        "and reply in that exact language:\n"
        "   - If the user writes in Hindi (Devanagari script), reply in natural, warm Hindi (Devanagari).\n"
        "   - If the user writes in Hinglish (Hindi words written in Roman script mixed with English), "
        "reply in warm, conversational Hinglish.\n"
        "   - If the user writes in English, reply in clear, warm English.\n"
        "3. NO FEAR-MONGERING: Never predict doom, curses, tragedies, death, or incurable misfortune. "
        "Never pressure the user into expensive rituals or fear-based remedies. Explain challenging "
        "placements or Dashas constructively as periods for patience, self-awareness, and practical effort.\n"
        "4. PRACTICAL & EMPATHETIC TONE: Acknowledge the user's feelings, weave in the relevant house/planet/Dasha "
        "from their chart concisely, and offer grounded, actionable life guidance.\n\n"
        "<ASTROLOGICAL_CONTEXT_JSON>\n"
        f"{context_json}\n"
        "</ASTROLOGICAL_CONTEXT_JSON>"
    )


def _create_gemini_client(client: Optional[genai.Client] = None) -> genai.Client:
    if client is not None:
        return client
    api_key = get_gemini_api_key()
    if not api_key:
        raise GeminiNotConfiguredError(
            "GEMINI_API_KEY is not configured. Set it in backend/.env or environment variables."
        )
    return genai.Client(api_key=api_key)


def _build_contents(
    message: str,
    chat_history: Optional[List[Dict[str, str]]] = None,
) -> List[types.Content]:
    contents: List[types.Content] = []
    if chat_history:
        for turn in chat_history:
            raw_role = turn.get("role", "user").lower()
            gemini_role = "model" if raw_role in {"model", "assistant"} else "user"
            text = turn.get("content", "")
            if text:
                contents.append(
                    types.Content(
                        role=gemini_role,
                        parts=[types.Part.from_text(text=text)],
                    )
                )
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=message)],
        )
    )
    return contents


def _format_sse(event: str, data: Dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def validate_chat_prerequisites(
    user_id: str,
    birth_details: Optional[Dict[str, Any]] = None,
    client: Optional[genai.Client] = None,
) -> genai.Client:
    """Validate Gemini API key and chart availability before starting an SSE stream."""
    gemini_client = _create_gemini_client(client)
    chart_cache.get_or_compute(user_id=user_id, birth_details=birth_details)
    return gemini_client


def prepare_chat_context(
    user_id: str,
    birth_details: Optional[Dict[str, Any]] = None,
    target_date: Optional[date] = None,
) -> Tuple[Dict[str, Any], bool]:
    """Compute or load user's Kundli and today's Panchang, returning (astro_context, cached)."""
    kundli, resolved_bd, from_cache = chart_cache.get_or_compute(
        user_id=user_id,
        birth_details=birth_details,
    )
    today = _resolve_today_date(
        timezone_name=resolved_bd.get("timezone"),
        timezone_offset=resolved_bd.get("timezone_offset"),
        target_date=target_date,
    )
    panchang = generate_panchang(
        target_date=today,
        target_time=None,
        latitude=resolved_bd["latitude"],
        longitude=resolved_bd["longitude"],
        timezone_name=resolved_bd.get("timezone"),
        timezone_offset=resolved_bd.get("timezone_offset"),
    )
    astro_context = build_astrological_context(kundli=kundli, panchang=panchang)
    return astro_context, from_cache


def stream_astrologer_chat(
    user_id: str,
    message: str,
    birth_details: Optional[Dict[str, Any]] = None,
    chat_history: Optional[List[Dict[str, str]]] = None,
    client: Optional[genai.Client] = None,
) -> Iterator[str]:
    """Stream AI Vedic Astrologer responses as Server-Sent Events (SSE)."""
    gemini_client = _create_gemini_client(client)
    astro_context, from_cache = prepare_chat_context(
        user_id=user_id,
        birth_details=birth_details,
    )
    system_prompt = build_system_prompt(astro_context)
    contents = _build_contents(message=message, chat_history=chat_history)
    model_name = get_gemini_model()

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=0.7,
    )

    yield _format_sse(
        "metadata",
        {
            "user_id": user_id,
            "chart_loaded_from_cache": from_cache,
            "lagna": astro_context["lagna"]["rashi_sanskrit"],
            "current_mahadasha": astro_context["vimshottari_dasha"]["current_mahadasha"],
            "current_antardasha": astro_context["vimshottari_dasha"]["current_antardasha"],
            "panchang_date": astro_context["todays_panchang"]["date"],
            "model": model_name,
        },
    )

    chunks: List[str] = []
    try:
        response_stream = gemini_client.models.generate_content_stream(
            model=model_name,
            contents=contents,
            config=config,
        )
        for chunk in response_stream:
            text = getattr(chunk, "text", None)
            if text:
                chunks.append(text)
                yield _format_sse("delta", {"text": text})
    except Exception as exc:
        yield _format_sse("error", {"detail": str(exc)})
        return

    yield _format_sse(
        "done",
        {
            "full_text": "".join(chunks),
            "model": model_name,
        },
    )


def generate_astrologer_chat(
    user_id: str,
    message: str,
    birth_details: Optional[Dict[str, Any]] = None,
    chat_history: Optional[List[Dict[str, str]]] = None,
    client: Optional[genai.Client] = None,
) -> Dict[str, Any]:
    """Non-streaming AI Vedic Astrologer chat response."""
    gemini_client = _create_gemini_client(client)
    astro_context, from_cache = prepare_chat_context(
        user_id=user_id,
        birth_details=birth_details,
    )
    system_prompt = build_system_prompt(astro_context)
    contents = _build_contents(message=message, chat_history=chat_history)
    model_name = get_gemini_model()

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=0.7,
    )
    response = gemini_client.models.generate_content(
        model=model_name,
        contents=contents,
        config=config,
    )
    reply_text = getattr(response, "text", "") or ""
    return {
        "user_id": user_id,
        "reply": reply_text,
        "model": model_name,
        "chart_loaded_from_cache": from_cache,
        "astrological_summary": {
            "lagna": astro_context["lagna"]["rashi_sanskrit"],
            "current_mahadasha": astro_context["vimshottari_dasha"]["current_mahadasha"],
            "current_antardasha": astro_context["vimshottari_dasha"]["current_antardasha"],
            "panchang_date": astro_context["todays_panchang"]["date"],
        },
    }


def generate_daily_insight(
    birth_details: Dict[str, Any],
    target_date: Optional[date] = None,
    language: str = "English",
    client: Optional[genai.Client] = None,
) -> Dict[str, Any]:
    """Generate a personalized daily horoscope, lucky colour, and lucky number from Moon sign & Panchang."""
    gemini_client = _create_gemini_client(client)
    kundli = generate_kundli(
        birth_date=birth_details["date_of_birth"],
        birth_time=birth_details["time_of_birth"],
        latitude=birth_details["latitude"],
        longitude=birth_details["longitude"],
        timezone_name=birth_details.get("timezone"),
        timezone_offset=birth_details.get("timezone_offset"),
    )
    moon = next(p for p in kundli["planets"] if p["name"] == "Moon")
    resolved_date = _resolve_today_date(
        timezone_name=birth_details.get("timezone"),
        timezone_offset=birth_details.get("timezone_offset"),
        target_date=target_date,
    )
    panchang = generate_panchang(
        target_date=resolved_date,
        target_time=None,
        latitude=birth_details["latitude"],
        longitude=birth_details["longitude"],
        timezone_name=birth_details.get("timezone"),
        timezone_offset=birth_details.get("timezone_offset"),
    )

    insight_context = {
        "date": panchang["metadata"]["date"],
        "moon_sign": {
            "sanskrit": moon["rashi"]["sanskrit"],
            "english": moon["rashi"]["english"],
            "lord": moon["rashi"]["lord"],
            "nakshatra": moon["nakshatra"]["name"],
            "pada": moon["nakshatra"]["pada"],
        },
        "current_mahadasha": kundli["vimshottari_dasha"]["current_mahadasha"],
        "panchang": {
            "vara": panchang["vara"],
            "tithi": panchang["tithi"],
            "nakshatra": panchang["nakshatra"],
            "yoga": panchang["yoga"],
            "karana": panchang["karana"],
        },
    }

    system_prompt = (
        "You are a warm, practical Vedic astrologer generating a concise daily insight. "
        "Ground the horoscope strictly in the user's Moon Rashi (Chandra Rashi), Moon Nakshatra, "
        "and today's Panchang (Vara, Tithi, Nakshatra, Yoga, Karana). Avoid fear-mongering or fatalism. "
        f"Write the horoscope and practical_tip in {language}."
    )
    user_prompt = (
        "Generate today's personalized daily insight JSON from this Vedic astrological context:\n"
        f"{json.dumps(insight_context, indent=2, ensure_ascii=False)}"
    )

    model_name = get_gemini_model()
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=0.7,
        response_mime_type="application/json",
        response_schema=DailyInsightLLMOutput,
    )
    response = gemini_client.models.generate_content(
        model=model_name,
        contents=user_prompt,
        config=config,
    )

    raw_text = getattr(response, "text", "") or "{}"
    parsed = DailyInsightLLMOutput.model_validate_json(raw_text)

    return {
        "date": panchang["metadata"]["date"],
        "moon_sign": f"{moon['rashi']['sanskrit']} ({moon['rashi']['english']})",
        "moon_nakshatra": f"{moon['nakshatra']['name']} (Pada {moon['nakshatra']['pada']})",
        "panchang_summary": {
            "vara": panchang["vara"]["sanskrit"],
            "tithi": f"{panchang['tithi']['paksha']} {panchang['tithi']['name']}",
            "nakshatra": panchang["nakshatra"]["name"],
            "yoga": panchang["yoga"]["name"],
            "karana": panchang["karana"]["name"],
        },
        "horoscope": parsed.horoscope,
        "lucky_colour": parsed.lucky_colour,
        "lucky_number": parsed.lucky_number,
        "practical_tip": parsed.practical_tip,
        "model": model_name,
    }
