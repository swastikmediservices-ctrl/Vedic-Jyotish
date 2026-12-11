"""Multilingual Text-to-Speech (TTS) and timestamped lip-sync viseme generator.

Supports:
1. Azure Cognitive Services Neural TTS with native Viseme output (<mstts:viseme/>).
2. ElevenLabs Multilingual v2 (/with-timestamps) mapped to normalized mouth shapes.
3. Graceful fallback when neither TTS credential is configured.
"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

import httpx

from app.config import (
    get_azure_speech_key,
    get_azure_speech_region,
    get_elevenlabs_api_key,
    get_elevenlabs_voice_id,
    get_tts_provider,
)

# Normalized mouth shapes consumed by the Flutter Talking Avatar widget:
# rest, closed_mbp, fv, th, open_aa, wide_ee, round_oo, neutral
AZURE_VISEME_TO_MOUTH: Dict[int, str] = {
    0: "rest",       # Silence
    1: "open_aa",    # ae, ax, ah
    2: "open_aa",    # aa
    3: "round_oo",   # ao
    4: "wide_ee",    # ey, eh, uh
    5: "open_aa",    # er
    6: "wide_ee",    # y, iy, ih, ix
    7: "round_oo",   # w, uw
    8: "round_oo",   # ow
    9: "open_aa",    # aw
    10: "round_oo",  # oy
    11: "open_aa",   # ay
    12: "neutral",   # h
    13: "round_oo",  # r
    14: "th",        # l
    15: "wide_ee",   # s, z
    16: "round_oo",  # sh, ch, jh, zh
    17: "th",        # th, dh
    18: "fv",        # f, v
    19: "th",        # d, t, n
    20: "neutral",   # k, g, ng
    21: "closed_mbp" # p, b, m
}

# Mapping locale codes / aliases -> Azure Neural TTS voice & BCP-47 xml:lang
AZURE_VOICE_MAP: Dict[str, tuple[str, str]] = {
    "en-us": ("en-US", "en-US-JennyNeural"),
    "en-in": ("en-IN", "en-IN-NeerjaNeural"),
    "en-gb": ("en-GB", "en-GB-SoniaNeural"),
    "en": ("en-IN", "en-IN-NeerjaNeural"),
    "english": ("en-IN", "en-IN-NeerjaNeural"),
    "hi-in": ("hi-IN", "hi-IN-SwaraNeural"),
    "hi": ("hi-IN", "hi-IN-SwaraNeural"),
    "hindi": ("hi-IN", "hi-IN-SwaraNeural"),
    "hinglish": ("en-IN", "en-IN-NeerjaNeural"),
    "bn-in": ("bn-IN", "bn-IN-TanishaaNeural"),
    "ta-in": ("ta-IN", "ta-IN-PallaviNeural"),
    "te-in": ("te-IN", "te-IN-ShrutiNeural"),
    "mr-in": ("mr-IN", "mr-IN-AarohiNeural"),
    "gu-in": ("gu-IN", "gu-IN-DhwaniNeural"),
    "kn-in": ("kn-IN", "kn-IN-SapnaNeural"),
    "ml-in": ("ml-IN", "ml-IN-SobhanaNeural"),
    "pa-in": ("pa-IN", "pa-IN-OjasNeural"),
    "es-es": ("es-ES", "es-ES-ElviraNeural"),
    "es": ("es-ES", "es-ES-ElviraNeural"),
    "fr-fr": ("fr-FR", "fr-FR-DeniseNeural"),
    "fr": ("fr-FR", "fr-FR-DeniseNeural"),
    "de-de": ("de-DE", "de-DE-KatjaNeural"),
    "de": ("de-DE", "de-DE-KatjaNeural"),
    "ja-jp": ("ja-JP", "ja-JP-NanamiNeural"),
    "ja": ("ja-JP", "ja-JP-NanamiNeural"),
    "ar-sa": ("ar-SA", "ar-SA-ZariyahNeural"),
    "ar": ("ar-SA", "ar-SA-ZariyahNeural"),
    "pt-br": ("pt-BR", "pt-BR-FranciscaNeural"),
    "zh-cn": ("zh-CN", "zh-CN-XiaoxiaoNeural"),
    "ko-kr": ("ko-KR", "ko-KR-SunHiNeural"),
}

_MARKDOWN_STRIP_RE = re.compile(r"[*_`#>]+")


@dataclass
class VisemeCue:
    """Single timestamped mouth-shape cue for avatar lip-sync."""

    offset_ms: int
    viseme_id: int
    mouth_shape: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "offset_ms": self.offset_ms,
            "viseme_id": self.viseme_id,
            "mouth_shape": self.mouth_shape,
        }


@dataclass
class TTSResult:
    """Synthesized speech audio and lip-sync viseme timeline."""

    audio_base64: Optional[str]
    audio_mime_type: Optional[str]
    visemes: List[Dict[str, Any]]
    provider: str
    tts_available: bool
    error_detail: Optional[str] = None


def clean_text_for_speech(text: str) -> str:
    """Strip markdown formatting characters so TTS reads natural spoken prose."""
    cleaned = _MARKDOWN_STRIP_RE.sub("", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def resolve_azure_voice(output_language: str) -> tuple[str, str]:
    """Resolve (xml_lang, voice_name) for an output language code or label."""
    key = output_language.strip().lower()
    if key in AZURE_VOICE_MAP:
        return AZURE_VOICE_MAP[key]
    short = key.split("-")[0] if "-" in key else key
    if short in AZURE_VOICE_MAP:
        return AZURE_VOICE_MAP[short]
    return ("en-IN", "en-IN-NeerjaNeural")


def _char_to_mouth_shape(ch: str) -> tuple[int, str]:
    """Map an alignment character to an approximate Azure viseme_id and mouth_shape."""
    c = ch.lower()
    if not c or c.isspace() or c in ".,!?;:-'\"()":
        return 0, "rest"
    if c in "mbpमबपभफ":
        return 21, "closed_mbp"
    if c in "fvफव":
        return 18, "fv"
    if c in "tdnlथदधतटडढणलन":
        return 19, "th"
    if c in "ouoौोऊउ":
        return 8, "round_oo"
    if c in "eiyeिीेैय":
        return 6, "wide_ee"
    if c in "aअआा":
        return 2, "open_aa"
    return 20, "neutral"


def synthesize_with_azure(
    text: str,
    output_language: str,
    speech_key: Optional[str] = None,
    speech_region: Optional[str] = None,
) -> TTSResult:
    """Synthesize speech and real-time Viseme events via Azure Cognitive Services Speech SDK."""
    import azure.cognitiveservices.speech as speechsdk

    key = speech_key or get_azure_speech_key()
    region = speech_region or get_azure_speech_region()
    if not key:
        raise ValueError("AZURE_SPEECH_KEY is not configured.")

    spoken_text = clean_text_for_speech(text)
    xml_lang, voice_name = resolve_azure_voice(output_language)

    speech_config = speechsdk.SpeechConfig(subscription=key, region=region)
    speech_config.set_speech_synthesis_output_format(
        speechsdk.SpeechSynthesisOutputFormat.Audio24Khz48KBitRateMonoMp3
    )

    # audio_config=None synthesizes into in-memory result.audio_data
    synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=None)

    visemes: List[Dict[str, Any]] = []

    def _on_viseme(evt: Any) -> None:
        offset_ms = int(round(float(evt.audio_offset) / 10_000.0))
        viseme_id = int(evt.viseme_id)
        visemes.append(
            VisemeCue(
                offset_ms=offset_ms,
                viseme_id=viseme_id,
                mouth_shape=AZURE_VISEME_TO_MOUTH.get(viseme_id, "neutral"),
            ).to_dict()
        )

    synthesizer.viseme_received.connect(_on_viseme)

    escaped_text = xml_escape(spoken_text)
    ssml = (
        f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' "
        f"xmlns:mstts='https://www.w3.org/2001/mstts' xml:lang='{xml_lang}'>"
        f"<voice name='{voice_name}'>"
        f"<mstts:viseme type='FacialExpression'/>"
        f"{escaped_text}"
        f"</voice></speak>"
    )

    result = synthesizer.speak_ssml_async(ssml).get()
    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        audio_b64 = base64.b64encode(bytes(result.audio_data)).decode("ascii")
        return TTSResult(
            audio_base64=audio_b64,
            audio_mime_type="audio/mpeg",
            visemes=visemes,
            provider="azure",
            tts_available=True,
        )

    if result.reason == speechsdk.ResultReason.Canceled:
        details = result.cancellation_details
        raise RuntimeError(
            f"Azure TTS canceled ({details.reason}): {details.error_details}"
        )

    raise RuntimeError(f"Azure TTS failed with reason: {result.reason}")


def alignment_to_visemes(alignment: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Convert ElevenLabs character alignment timestamps into deduplicated VisemeCue dicts."""
    chars = alignment.get("characters") or []
    starts = alignment.get("character_start_times_seconds") or []
    ends = alignment.get("character_end_times_seconds") or []

    cues: List[Dict[str, Any]] = []
    last_shape: Optional[str] = None

    for idx, ch in enumerate(chars):
        if idx >= len(starts):
            break
        offset_ms = int(round(float(starts[idx]) * 1000.0))
        viseme_id, shape = _char_to_mouth_shape(str(ch))
        if shape != last_shape:
            cues.append(
                VisemeCue(
                    offset_ms=offset_ms,
                    viseme_id=viseme_id,
                    mouth_shape=shape,
                ).to_dict()
            )
            last_shape = shape

    if ends:
        final_ms = int(round(float(ends[-1]) * 1000.0))
        cues.append(VisemeCue(offset_ms=final_ms, viseme_id=0, mouth_shape="rest").to_dict())

    return cues


def synthesize_with_elevenlabs(
    text: str,
    api_key: Optional[str] = None,
    voice_id: Optional[str] = None,
) -> TTSResult:
    """Synthesize multilingual speech + character timestamps via ElevenLabs v2 REST API."""
    key = api_key or get_elevenlabs_api_key()
    vid = voice_id or get_elevenlabs_voice_id()
    if not key:
        raise ValueError("ELEVENLABS_API_KEY is not configured.")

    spoken_text = clean_text_for_speech(text)
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps"

    resp = httpx.post(
        url,
        headers={
            "xi-api-key": key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json={
            "text": spoken_text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.5,
                "similarity_boost": 0.75,
            },
        },
        timeout=45.0,
    )
    resp.raise_for_status()
    payload = resp.json()

    audio_b64 = payload.get("audio_base64")
    alignment = payload.get("alignment") or {}
    visemes = alignment_to_visemes(alignment)

    return TTSResult(
        audio_base64=audio_b64,
        audio_mime_type="audio/mpeg",
        visemes=visemes,
        provider="elevenlabs",
        tts_available=bool(audio_b64),
    )


def synthesize_speech_with_visemes(
    text: str,
    output_language: str = "en-US",
) -> TTSResult:
    """Synthesize speech + visemes using configured provider (Azure -> ElevenLabs -> none)."""
    mode = get_tts_provider()
    if mode == "none":
        return TTSResult(
            audio_base64=None,
            audio_mime_type=None,
            visemes=[],
            provider="none",
            tts_available=False,
        )

    azure_key = get_azure_speech_key()
    eleven_key = get_elevenlabs_api_key()

    try:
        if mode == "azure" or (mode == "auto" and azure_key):
            return synthesize_with_azure(text=text, output_language=output_language)
        if mode == "elevenlabs" or (mode == "auto" and eleven_key):
            return synthesize_with_elevenlabs(text=text)
    except Exception as exc:
        return TTSResult(
            audio_base64=None,
            audio_mime_type=None,
            visemes=[],
            provider=mode,
            tts_available=False,
            error_detail=str(exc),
        )

    return TTSResult(
        audio_base64=None,
        audio_mime_type=None,
        visemes=[],
        provider="none",
        tts_available=False,
        error_detail="No TTS credentials configured (set AZURE_SPEECH_KEY or ELEVENLABS_API_KEY).",
    )
