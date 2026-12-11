"""Pydantic request and response schemas for the Vedic Astrology API."""

from __future__ import annotations

import datetime
from typing import Any, Dict, List, Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator


class BirthDetails(BaseModel):
    """Birth date, time, and geographic coordinates."""

    date_of_birth: datetime.date = Field(..., description="Date of birth in YYYY-MM-DD format")
    time_of_birth: datetime.time = Field(
        ..., description="Local time of birth in HH:MM or HH:MM:SS format"
    )
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in decimal degrees")
    longitude: float = Field(
        ..., ge=-180.0, le=180.0, description="Longitude in decimal degrees"
    )
    timezone: Optional[str] = Field(
        default=None,
        description="Optional IANA timezone name (e.g. 'Asia/Kolkata'). Overrides timezone_offset.",
    )
    timezone_offset: Optional[float] = Field(
        default=None,
        ge=-12.0,
        le=14.0,
        description="Optional UTC offset in hours (e.g. 5.5 for IST). Defaults to 0.0 (UTC) if timezone is omitted.",
    )

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            try:
                ZoneInfo(value)
            except ZoneInfoNotFoundError as exc:
                raise ValueError(f"Unknown IANA timezone: '{value}'") from exc
        return value


class KundliRequest(BirthDetails):
    """Request payload for /api/kundli."""

    house_system: Literal["whole_sign", "equal", "placidus", "sripati"] = Field(
        default="whole_sign",
        description="House division system (default 'whole_sign' for standard Parashari Rashi chart).",
    )
    use_true_node: bool = Field(
        default=False,
        description="Use True Lunar Node instead of Mean Lunar Node for Rahu/Ketu.",
    )
    reference_datetime: Optional[datetime.datetime] = Field(
        default=None,
        description="Optional reference datetime for determining active Mahadasha/Antardasha.",
    )
    force_recalculate: bool = Field(
        default=False,
        description="Bypass DB cache and recompute Kundli.",
    )


class PanchangRequest(BaseModel):
    """Request payload for /api/panchang."""

    date: datetime.date = Field(..., description="Target calendar date in YYYY-MM-DD format")
    time: Optional[datetime.time] = Field(
        default=None,
        description="Optional local time (HH:MM:SS). Defaults to local Sunrise if omitted.",
    )
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in decimal degrees")
    longitude: float = Field(
        ..., ge=-180.0, le=180.0, description="Longitude in decimal degrees"
    )
    timezone: Optional[str] = Field(
        default=None,
        description="Optional IANA timezone name (e.g. 'Asia/Kolkata').",
    )
    timezone_offset: Optional[float] = Field(
        default=None,
        ge=-12.0,
        le=14.0,
        description="Optional UTC offset in hours (e.g. 5.5 for IST). Defaults to 0.0 (UTC).",
    )

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            try:
                ZoneInfo(value)
            except ZoneInfoNotFoundError as exc:
                raise ValueError(f"Unknown IANA timezone: '{value}'") from exc
        return value


class MatchmakingRequest(BaseModel):
    """Request payload for /api/matchmaking (Ashtakoota Gun Milan)."""

    bride: BirthDetails
    groom: BirthDetails


class KundliResponse(BaseModel):
    metadata: Dict[str, Any]
    lagna: Dict[str, Any]
    houses: List[Dict[str, Any]]
    planets: List[Dict[str, Any]]
    vimshottari_dasha: Dict[str, Any]


class PanchangResponse(BaseModel):
    metadata: Dict[str, Any]
    vara: Dict[str, str]
    tithi: Dict[str, Any]
    nakshatra: Dict[str, Any]
    yoga: Dict[str, Any]
    karana: Dict[str, Any]


class MatchmakingResponse(BaseModel):
    total_points: float
    max_points: float
    percentage: float
    is_recommended: bool
    verdict: str
    kootas: List[Dict[str, Any]]
    doshas: List[str]
    manglik_analysis: Dict[str, Any]
    bride_summary: Dict[str, Any]
    groom_summary: Dict[str, Any]


class ChatTurn(BaseModel):
    """Single historical turn in a conversation."""

    role: Literal["user", "assistant", "model"] = Field(
        ..., description="Speaker role ('user' or 'assistant'/'model')."
    )
    content: str = Field(..., min_length=1, description="Message text.")


class ChatRequest(BaseModel):
    """Request payload for /api/chat."""

    user_id: Optional[str] = Field(
        default=None,
        description="Optional user identifier (must match authenticated JWT subject if provided).",
    )
    birth_details: Optional[BirthDetails] = Field(
        default=None,
        description="Birth details. Required if not yet stored in users table; optional on follow-up turns.",
    )
    message: str = Field(..., min_length=1, description="User's question or message.")
    chat_history: Optional[List[ChatTurn]] = Field(
        default=None,
        description="Optional fallback conversation turns when DB history is empty.",
    )
    input_language: str = Field(
        default="auto",
        description="Input language hint or BCP-47 locale (e.g. 'auto', 'hi-IN', 'en-US', 'ja-JP').",
    )
    output_language: str = Field(
        default="auto",
        description="Requested output language/locale (e.g. 'auto', 'en-US', 'hi-IN', 'ja-JP', 'es-ES').",
    )
    include_tts: bool = Field(
        default=False,
        description="If true, synthesize speech audio + visemes for the AI reply.",
    )
    stream: bool = Field(
        default=True,
        description="Stream response via Server-Sent Events (default True). Set False for a single JSON response.",
    )


class VisemeCueResponse(BaseModel):
    """Single timestamped mouth-shape cue for avatar lip-sync."""

    offset_ms: int
    viseme_id: int
    mouth_shape: str


class RemedyItemResponse(BaseModel):
    """Saved Vedic remedy returned by API."""

    id: int
    title: str
    description: str
    is_completed: bool
    created_at: Optional[datetime.datetime] = None


class RemedyUpdateRequest(BaseModel):
    """Payload to mark a remedy completed or pending."""

    is_completed: bool


class ChatMessageResponse(BaseModel):
    """Persisted chat message item."""

    id: int
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime.datetime


class ChatResponse(BaseModel):
    """JSON response when /api/chat is called with stream=False."""

    user_id: str
    reply: str
    model: str
    input_language: str = "auto"
    output_language: str = "auto"
    chart_loaded_from_cache: bool
    history_messages_loaded: int = 0
    remaining_credits: Optional[int] = None
    plan_name: Optional[str] = None
    saved_remedies: List[RemedyItemResponse] = Field(default_factory=list)
    astrological_summary: Dict[str, Any]
    audio_base64: Optional[str] = None
    audio_mime_type: Optional[str] = None
    visemes: List[VisemeCueResponse] = Field(default_factory=list)
    tts_provider: Optional[str] = None
    tts_available: bool = False


class VoiceChatResponse(BaseModel):
    """Response payload for /api/voice-chat."""

    user_id: str
    user_transcript: str
    detected_input_language: str
    output_language: str
    reply: str
    model: str
    chart_loaded_from_cache: bool
    history_messages_loaded: int = 0
    remaining_credits: Optional[int] = None
    plan_name: Optional[str] = None
    saved_remedies: List[RemedyItemResponse] = Field(default_factory=list)
    astrological_summary: Dict[str, Any]
    audio_base64: Optional[str] = None
    audio_mime_type: Optional[str] = None
    visemes: List[VisemeCueResponse] = Field(default_factory=list)
    tts_provider: str = "none"
    tts_available: bool = False


class BillingPlanResponse(BaseModel):
    """Transparent one-time plan option (no hidden auto-mandates)."""

    plan_id: str
    title: str
    description: str
    amount_paise: int
    display_price: str
    currency: str
    credits_granted: int
    duration_days: int
    auto_mandate: bool


class BillingStatusResponse(BaseModel):
    """Current user's remaining free/paid credits and active plan status."""

    user_id: str
    free_credits: int
    plan_name: str
    plan_expires_at: Optional[str] = None
    has_active_unlimited_plan: bool
    auto_mandate_enabled: bool = False


class CreateOrderRequest(BaseModel):
    """Request payload for /api/payments/create-order."""

    plan_id: Literal["pack_25", "monthly_30d"]


class CreateOrderResponse(BaseModel):
    """Razorpay order payload returned to client checkout."""

    order_id: str
    amount_paise: int
    currency: str
    razorpay_key_id: str
    plan: BillingPlanResponse
    auto_mandate: bool = False


class VerifyWebhookPayload(BaseModel):
    """Optional client-side payment verification payload when not sent as Razorpay server webhook."""

    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class VerifyPaymentResponse(BaseModel):
    """Result of /api/payments/verify-webhook."""

    status: str
    order_id: str
    plan_id: Optional[str] = None
    billing_status: Optional[BillingStatusResponse] = None


class DailyInsightRequest(BaseModel):
    """Request payload for /api/daily-insight."""

    birth_details: BirthDetails
    date: Optional[datetime.date] = Field(
        default=None,
        description="Optional target date (YYYY-MM-DD). Defaults to today in the user's timezone.",
    )
    language: str = Field(
        default="English",
        description="Preferred output language (e.g., 'English', 'Hindi', 'Hinglish').",
    )


class DailyInsightResponse(BaseModel):
    """Response payload for /api/daily-insight."""

    date: str
    moon_sign: str
    moon_nakshatra: str
    panchang_summary: Dict[str, str]
    horoscope: str
    lucky_colour: str
    lucky_number: int
    practical_tip: str
    model: str
