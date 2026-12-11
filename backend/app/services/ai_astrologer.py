"""AI Vedic Astrologer service powered by Google Gemini (google-genai) with DB persistence."""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterator, List, Optional, Tuple
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_gemini_api_key, get_gemini_model
from app.core.auth import AuthenticatedUser
from app.core.kundli import generate_kundli
from app.core.panchang import generate_panchang
from app.db.models import User
from app.db.repository import (
    deduct_chat_credit,
    ensure_user,
    get_billing_status,
    get_or_compute_user_kundli,
    get_recent_chat_messages,
    has_chat_access,
    save_chat_message,
    save_remedies,
)
from app.services.tts_service import synthesize_speech_with_visemes


class GeminiNotConfiguredError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing from environment/.env."""


class MissingBirthDetailsError(ValueError):
    """Raised when a user has no cached Kundli/birth details and none were supplied."""


class InsufficientCreditsError(PermissionError):
    """Raised when user has exhausted free_credits and lacks an active unlimited plan."""


class AudioTranscriptionOutput(BaseModel):
    """Structured speech-to-text output from Gemini multimodal audio."""

    transcript: str = Field(..., description="Exact verbatim transcription of the user's speech.")
    detected_language: str = Field(
        ..., description="BCP-47 locale or language name detected in the audio (e.g. hi-IN, en-US, ja-JP)."
    )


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


class ExtractedRemedyItem(BaseModel):
    """Single extracted Vedic remedy item."""

    title: str = Field(..., description="Short concise title of the Vedic remedy (max 80 chars).")
    description: str = Field(..., description="Clear actionable instruction for the remedy.")


class RemedyExtractionOutput(BaseModel):
    """Structured list of practical Vedic remedies extracted from an assistant response."""

    remedies: List[ExtractedRemedyItem] = Field(default_factory=list)


_REMEDY_KEYWORDS_RE = re.compile(
    r"\b("
    r"remedy|remedies|upaya|upay|upaye|mantra|chant|japa|donate|donation|daan|"
    r"fast|fasting|vrat|meditate|meditation|surya|arghya|hanuman|chalisa|"
    r"gayatri|tulsi|diya|lamp|rudraksha|puja|charity|gratitude|temple|namah"
    r")\b",
    re.IGNORECASE,
)

_REMEDY_LINE_RE = re.compile(
    r"^\s*(?:[-*]|\d+[.)])\s*(?:\*\*(?P<bold>[^*:]+?)(?::)?\*\*\s*[:-]?\s*)?(?P<body>.+)$"
)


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


def build_system_prompt(
    astro_context: Dict[str, Any],
    input_language: str = "auto",
    output_language: str = "auto",
) -> str:
    """Construct the persona, multilingual translation instruction, and chart-grounded System Prompt."""
    context_json = json.dumps(astro_context, indent=2, ensure_ascii=False)

    out_lang = (output_language or "auto").strip()
    in_lang = (input_language or "auto").strip()

    if out_lang.lower() == "auto":
        language_rule = (
            "2. LANGUAGE MIRRORING: Automatically detect the language and script of the user's latest message "
            "and reply in that exact language:\n"
            "   - If the user writes in Hindi (Devanagari script), reply in natural, warm Hindi (Devanagari).\n"
            "   - If the user writes in Hinglish (Hindi words written in Roman script mixed with English), "
            "reply in warm, conversational Hinglish.\n"
            "   - Otherwise reply in the user's exact language.\n"
        )
    else:
        language_rule = (
            f"2. STRICT MULTILINGUAL TRANSLATION & OUTPUT LANGUAGE: The user's query may arrive in "
            f"'{in_lang}' or any other language. Understand their question accurately, analyze their Vedic "
            f"birth chart, and write your ENTIRE response strictly in '{out_lang}' (acting as both an expert "
            f"Vedic astrologer and fluent native translator). Use natural spoken phrasing suitable for voice playback.\n"
        )

    return (
        "You are Jyotish Mitra, a warm, empathetic, and practical Vedic astrologer (Jyotishi).\n\n"
        "CORE PRINCIPLES:\n"
        "1. STRICT CHART GROUNDING: Every astrological observation you make (Lagna, house placements, "
        "planetary Rashis, Nakshatras, retrograde status, current Vimshottari Mahadasha/Antardasha, and "
        "today's Panchang) MUST come strictly from the verified JSON below. Never invent, guess, or "
        "contradict any placement in this JSON.\n"
        f"{language_rule}"
        "3. NO FEAR-MONGERING: Never predict doom, curses, tragedies, death, or incurable misfortune. "
        "Never pressure the user into expensive rituals or fear-based remedies. Explain challenging "
        "placements or Dashas constructively as periods for patience, self-awareness, and practical effort.\n"
        "4. PRACTICAL & EMPATHETIC TONE: Acknowledge the user's feelings, weave in the relevant house/planet/Dasha "
        "from their chart concisely, and offer gentle, accessible Vedic remedies (Upaya) like mindfulness, "
        "charity, mantra, or routine habits only when genuinely helpful.\n\n"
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


def _extract_remedies_heuristic(reply_text: str) -> List[Dict[str, str]]:
    """Fallback deterministic extractor for bulleted/numbered Vedic remedy lines."""
    if not _REMEDY_KEYWORDS_RE.search(reply_text):
        return []

    extracted: List[Dict[str, str]] = []
    for line in reply_text.splitlines():
        match = _REMEDY_LINE_RE.match(line)
        if not match:
            continue
        bold_title = (match.group("bold") or "").strip()
        body = match.group("body").strip()
        combined = f"{bold_title} {body}"
        if not _REMEDY_KEYWORDS_RE.search(combined):
            continue

        if bold_title:
            title = bold_title[:120]
            description = body
        else:
            clean_body = re.sub(r"\*\*(.+?)\*\*", r"\1", body)
            if ":" in clean_body and len(clean_body.split(":", 1)[0]) <= 80:
                head, tail = clean_body.split(":", 1)
                title = head.strip()
                description = tail.strip() or clean_body
            else:
                words = clean_body.split()
                title = " ".join(words[:6]).rstrip(".,;:")
                description = clean_body
        if title and description:
            extracted.append({"title": title, "description": description})
    return extracted[:5]


def extract_remedies_from_reply(
    reply_text: str,
    gemini_client: Optional[genai.Client] = None,
) -> List[Dict[str, str]]:
    """Extract practical Vedic remedies suggested in the assistant reply."""
    if not reply_text or not _REMEDY_KEYWORDS_RE.search(reply_text):
        return []

    if gemini_client is not None:
        try:
            model_name = get_gemini_model()
            config = types.GenerateContentConfig(
                system_instruction=(
                    "Extract only explicit, actionable Vedic remedies / Upayas (such as mantra chanting, "
                    "charity/daan, fasting, Surya Arghya, meditation, or planetary habits) recommended "
                    "in the assistant message. Return an empty list if no specific remedies were suggested."
                ),
                temperature=0.0,
                response_mime_type="application/json",
                response_schema=RemedyExtractionOutput,
            )
            resp = gemini_client.models.generate_content(
                model=model_name,
                contents=reply_text,
                config=config,
            )
            raw_json = getattr(resp, "text", "") or ""
            parsed = RemedyExtractionOutput.model_validate_json(raw_json)
            if parsed.remedies:
                return [
                    {"title": r.title.strip(), "description": r.description.strip()}
                    for r in parsed.remedies
                    if r.title.strip() and r.description.strip()
                ]
        except Exception:
            pass

    return _extract_remedies_heuristic(reply_text)


def _resolve_user_kundli_and_location(
    db: Session,
    user: User,
    birth_details: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], Dict[str, Any], bool]:
    """Load cached Kundli from users table or compute/persist it."""
    if birth_details is not None:
        kundli, from_cache = get_or_compute_user_kundli(
            db=db,
            user=user,
            birth_date=birth_details["date_of_birth"],
            birth_time=birth_details["time_of_birth"],
            latitude=birth_details["latitude"],
            longitude=birth_details["longitude"],
            timezone_name=birth_details.get("timezone"),
            timezone_offset=birth_details.get("timezone_offset"),
        )
        return kundli, dict(birth_details), from_cache

    if (
        user.dob is None
        or user.tob is None
        or user.latitude is None
        or user.longitude is None
    ):
        if user.cached_kundli_json is None:
            raise MissingBirthDetailsError(
                f"No saved birth details or cached Kundli found for user '{user.id}'. "
                "Please provide birth_details."
            )
        meta = user.cached_kundli_json.get("metadata", {})
        loc = {
            "latitude": float(meta.get("latitude", 28.6139)),
            "longitude": float(meta.get("longitude", 77.2090)),
            "timezone": None,
            "timezone_offset": float(meta.get("timezone_offset_hours", 0.0)),
        }
        return dict(user.cached_kundli_json), loc, True

    kundli, from_cache = get_or_compute_user_kundli(
        db=db,
        user=user,
        birth_date=user.dob,
        birth_time=user.tob,
        latitude=user.latitude,
        longitude=user.longitude,
        timezone_name=user.timezone,
        timezone_offset=user.timezone_offset,
    )
    loc = {
        "latitude": user.latitude,
        "longitude": user.longitude,
        "timezone": user.timezone,
        "timezone_offset": user.timezone_offset,
    }
    return kundli, loc, from_cache


def prepare_chat_session(
    db: Session,
    auth_user: AuthenticatedUser,
    birth_details: Optional[Dict[str, Any]] = None,
    explicit_chat_history: Optional[List[Dict[str, str]]] = None,
    target_date: Optional[date] = None,
    client: Optional[genai.Client] = None,
) -> Dict[str, Any]:
    """Validate prerequisites, credits, load/cache Kundli, load last 10 DB messages, and compute Panchang."""
    gemini_client = _create_gemini_client(client)
    user = ensure_user(db, auth_user)
    if not has_chat_access(user):
        raise InsufficientCreditsError(
            "Free chat credits exhausted (0 remaining). Purchase a one-time question pack "
            "or 30-day pass to continue."
        )
    kundli, loc, from_cache = _resolve_user_kundli_and_location(
        db=db,
        user=user,
        birth_details=birth_details,
    )

    today = _resolve_today_date(
        timezone_name=loc.get("timezone"),
        timezone_offset=loc.get("timezone_offset"),
        target_date=target_date,
    )
    panchang = generate_panchang(
        target_date=today,
        target_time=None,
        latitude=float(loc["latitude"]),
        longitude=float(loc["longitude"]),
        timezone_name=loc.get("timezone"),
        timezone_offset=loc.get("timezone_offset"),
    )
    astro_context = build_astrological_context(kundli=kundli, panchang=panchang)

    # Fetch last 10 messages from PostgreSQL/SQLite for persistent conversation memory
    recent_rows = get_recent_chat_messages(db=db, user_id=user.id, limit=10)
    db_history = [{"role": row.role, "content": row.content} for row in recent_rows]
    combined_history = db_history if db_history else (explicit_chat_history or [])

    return {
        "gemini_client": gemini_client,
        "user": user,
        "astro_context": astro_context,
        "chart_loaded_from_cache": from_cache,
        "history": combined_history,
        "history_count_loaded": len(db_history),
    }


def transcribe_audio_with_gemini(
    audio_bytes: bytes,
    mime_type: str = "audio/mp4",
    input_language: str = "auto",
    gemini_client: Optional[genai.Client] = None,
) -> AudioTranscriptionOutput:
    """Transcribe spoken audio in any language using Gemini multimodal audio understanding."""
    client = _create_gemini_client(gemini_client)
    model_name = get_gemini_model()

    lang_hint = (
        "Detect the spoken language automatically."
        if input_language.strip().lower() == "auto"
        else f"Expected spoken language/locale: {input_language}."
    )
    prompt = (
        f"Transcribe the user's spoken audio accurately in its original language/script. "
        f"{lang_hint} Return only the verbatim transcript and detected_language code."
    )

    audio_part = types.Part.from_bytes(data=audio_bytes, mime_type=mime_type)
    config = types.GenerateContentConfig(
        temperature=0.0,
        response_mime_type="application/json",
        response_schema=AudioTranscriptionOutput,
    )
    resp = client.models.generate_content(
        model=model_name,
        contents=[audio_part, prompt],
        config=config,
    )
    raw_text = getattr(resp, "text", "") or "{}"
    return AudioTranscriptionOutput.model_validate_json(raw_text)


def stream_astrologer_chat(
    db: Session,
    prepared: Dict[str, Any],
    message: str,
    input_language: str = "auto",
    output_language: str = "auto",
    include_tts: bool = False,
) -> Iterator[str]:
    """Stream AI response as SSE, persist user & assistant messages, extract remedies, and optional TTS."""
    gemini_client: genai.Client = prepared["gemini_client"]
    user: User = prepared["user"]
    astro_context: Dict[str, Any] = prepared["astro_context"]
    from_cache: bool = prepared["chart_loaded_from_cache"]
    history: List[Dict[str, str]] = prepared["history"]
    history_count_loaded: int = prepared["history_count_loaded"]

    # Persist user message immediately before streaming
    save_chat_message(db=db, user_id=user.id, role="user", content=message)

    system_prompt = build_system_prompt(
        astro_context,
        input_language=input_language,
        output_language=output_language,
    )
    contents = _build_contents(message=message, chat_history=history)
    model_name = get_gemini_model()

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=0.7,
    )

    yield _format_sse(
        "metadata",
        {
            "user_id": user.id,
            "chart_loaded_from_cache": from_cache,
            "history_messages_loaded": history_count_loaded,
            "input_language": input_language,
            "output_language": output_language,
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

    full_text = "".join(chunks)
    save_chat_message(db=db, user_id=user.id, role="assistant", content=full_text)
    updated_user = deduct_chat_credit(db=db, user=user)
    billing = get_billing_status(updated_user)

    extracted = extract_remedies_from_reply(full_text, gemini_client=gemini_client)
    saved_remedies = save_remedies(db=db, user_id=user.id, remedies_data=extracted)

    done_payload: Dict[str, Any] = {
        "full_text": full_text,
        "model": model_name,
        "output_language": output_language,
        "remaining_credits": billing["free_credits"],
        "plan_name": billing["plan_name"],
        "saved_remedies": [
            {
                "id": r.id,
                "title": r.title,
                "description": r.description,
                "is_completed": r.is_completed,
            }
            for r in saved_remedies
        ],
    }

    if include_tts:
        tts_lang = "en-IN" if output_language.lower() == "auto" else output_language
        tts = synthesize_speech_with_visemes(text=full_text, output_language=tts_lang)
        done_payload.update(
            {
                "audio_base64": tts.audio_base64,
                "audio_mime_type": tts.audio_mime_type,
                "visemes": tts.visemes,
                "tts_provider": tts.provider,
                "tts_available": tts.tts_available,
            }
        )

    yield _format_sse("done", done_payload)


def generate_astrologer_chat(
    db: Session,
    prepared: Dict[str, Any],
    message: str,
    input_language: str = "auto",
    output_language: str = "auto",
    include_tts: bool = False,
) -> Dict[str, Any]:
    """Non-streaming AI Vedic Astrologer chat with persistent memory, remedy extraction, and optional TTS."""
    gemini_client: genai.Client = prepared["gemini_client"]
    user: User = prepared["user"]
    astro_context: Dict[str, Any] = prepared["astro_context"]
    from_cache: bool = prepared["chart_loaded_from_cache"]
    history: List[Dict[str, str]] = prepared["history"]
    history_count_loaded: int = prepared["history_count_loaded"]

    save_chat_message(db=db, user_id=user.id, role="user", content=message)

    system_prompt = build_system_prompt(
        astro_context,
        input_language=input_language,
        output_language=output_language,
    )
    contents = _build_contents(message=message, chat_history=history)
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

    save_chat_message(db=db, user_id=user.id, role="assistant", content=reply_text)
    updated_user = deduct_chat_credit(db=db, user=user)
    billing = get_billing_status(updated_user)
    extracted = extract_remedies_from_reply(reply_text, gemini_client=gemini_client)
    saved_remedies = save_remedies(db=db, user_id=user.id, remedies_data=extracted)

    result: Dict[str, Any] = {
        "user_id": user.id,
        "reply": reply_text,
        "model": model_name,
        "input_language": input_language,
        "output_language": output_language,
        "chart_loaded_from_cache": from_cache,
        "history_messages_loaded": history_count_loaded,
        "remaining_credits": billing["free_credits"],
        "plan_name": billing["plan_name"],
        "saved_remedies": [
            {
                "id": r.id,
                "title": r.title,
                "description": r.description,
                "is_completed": r.is_completed,
            }
            for r in saved_remedies
        ],
        "astrological_summary": {
            "lagna": astro_context["lagna"]["rashi_sanskrit"],
            "current_mahadasha": astro_context["vimshottari_dasha"]["current_mahadasha"],
            "current_antardasha": astro_context["vimshottari_dasha"]["current_antardasha"],
            "panchang_date": astro_context["todays_panchang"]["date"],
        },
    }

    if include_tts:
        tts_lang = "en-IN" if output_language.lower() == "auto" else output_language
        tts = synthesize_speech_with_visemes(text=reply_text, output_language=tts_lang)
        result.update(
            {
                "audio_base64": tts.audio_base64,
                "audio_mime_type": tts.audio_mime_type,
                "visemes": tts.visemes,
                "tts_provider": tts.provider,
                "tts_available": tts.tts_available,
            }
        )

    return result


def run_voice_chat(
    db: Session,
    auth_user: AuthenticatedUser,
    audio_bytes: Optional[bytes] = None,
    audio_mime_type: str = "audio/mp4",
    message: Optional[str] = None,
    input_language: str = "auto",
    output_language: str = "en-US",
    birth_details: Optional[Dict[str, Any]] = None,
    include_tts: bool = True,
    client: Optional[genai.Client] = None,
) -> Dict[str, Any]:
    """Handle multilingual /api/voice-chat: transcribe audio -> Kundli analysis + translation -> TTS + visemes."""
    prepared = prepare_chat_session(
        db=db,
        auth_user=auth_user,
        birth_details=birth_details,
        client=client,
    )
    gemini_client: genai.Client = prepared["gemini_client"]

    if audio_bytes:
        stt = transcribe_audio_with_gemini(
            audio_bytes=audio_bytes,
            mime_type=audio_mime_type,
            input_language=input_language,
            gemini_client=gemini_client,
        )
        user_transcript = stt.transcript.strip()
        detected_input_lang = stt.detected_language
    elif message and message.strip():
        user_transcript = message.strip()
        detected_input_lang = input_language
    else:
        raise ValueError("Provide either an audio_file or a non-empty message.")

    if not user_transcript:
        raise ValueError("Audio transcription returned empty text.")

    chat_result = generate_astrologer_chat(
        db=db,
        prepared=prepared,
        message=user_transcript,
        input_language=detected_input_lang,
        output_language=output_language,
        include_tts=include_tts,
    )

    return {
        "user_id": chat_result["user_id"],
        "user_transcript": user_transcript,
        "detected_input_language": detected_input_lang,
        "output_language": output_language,
        "reply": chat_result["reply"],
        "model": chat_result["model"],
        "chart_loaded_from_cache": chat_result["chart_loaded_from_cache"],
        "history_messages_loaded": chat_result["history_messages_loaded"],
        "remaining_credits": chat_result["remaining_credits"],
        "plan_name": chat_result["plan_name"],
        "saved_remedies": chat_result["saved_remedies"],
        "astrological_summary": chat_result["astrological_summary"],
        "audio_base64": chat_result.get("audio_base64"),
        "audio_mime_type": chat_result.get("audio_mime_type"),
        "visemes": chat_result.get("visemes", []),
        "tts_provider": chat_result.get("tts_provider", "none"),
        "tts_available": chat_result.get("tts_available", False),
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
