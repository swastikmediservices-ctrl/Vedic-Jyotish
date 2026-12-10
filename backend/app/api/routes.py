"""FastAPI endpoints for Kundli, Panchang, Matchmaking, AI Astrologer Chat, and Daily Insight."""

from __future__ import annotations

from datetime import date, time
from typing import Any, Dict, Literal, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.core.kundli import generate_kundli
from app.core.matchmaking import evaluate_matchmaking
from app.core.panchang import generate_panchang
from app.schemas import (
    ChatRequest,
    ChatResponse,
    DailyInsightRequest,
    DailyInsightResponse,
    KundliRequest,
    KundliResponse,
    MatchmakingRequest,
    MatchmakingResponse,
    PanchangRequest,
    PanchangResponse,
)
from app.services.ai_astrologer import (
    GeminiNotConfiguredError,
    MissingBirthDetailsError,
    generate_astrologer_chat,
    generate_daily_insight,
    stream_astrologer_chat,
    validate_chat_prerequisites,
)

router = APIRouter(prefix="/api", tags=["Vedic Astrology"])


@router.post("/kundli", response_model=KundliResponse)
def post_kundli(payload: KundliRequest) -> KundliResponse:
    """Compute Vedic Kundli (Lagna, 12 houses, 9 Grahas, Vimshottari Dasha)."""
    result = generate_kundli(
        birth_date=payload.date_of_birth,
        birth_time=payload.time_of_birth,
        latitude=payload.latitude,
        longitude=payload.longitude,
        timezone_name=payload.timezone,
        timezone_offset=payload.timezone_offset,
        house_system=payload.house_system,
        use_true_node=payload.use_true_node,
        reference_datetime=payload.reference_datetime,
    )
    return KundliResponse(**result)


@router.get("/kundli", response_model=KundliResponse)
def get_kundli(
    date_of_birth: date = Query(..., description="YYYY-MM-DD"),
    time_of_birth: time = Query(..., description="HH:MM or HH:MM:SS"),
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    timezone: Optional[str] = Query(default=None),
    timezone_offset: Optional[float] = Query(default=None, ge=-12.0, le=14.0),
    house_system: Literal["whole_sign", "equal", "placidus", "sripati"] = Query(
        default="whole_sign"
    ),
    use_true_node: bool = Query(default=False),
) -> KundliResponse:
    """GET variant of /api/kundli for convenience."""
    req = KundliRequest(
        date_of_birth=date_of_birth,
        time_of_birth=time_of_birth,
        latitude=latitude,
        longitude=longitude,
        timezone=timezone,
        timezone_offset=timezone_offset,
        house_system=house_system,
        use_true_node=use_true_node,
    )
    return post_kundli(req)


@router.post("/panchang", response_model=PanchangResponse)
def post_panchang(payload: PanchangRequest) -> PanchangResponse:
    """Compute daily Vedic Panchang (Vara, Tithi, Nakshatra, Yoga, Karana)."""
    result = generate_panchang(
        target_date=payload.date,
        target_time=payload.time,
        latitude=payload.latitude,
        longitude=payload.longitude,
        timezone_name=payload.timezone,
        timezone_offset=payload.timezone_offset,
    )
    return PanchangResponse(**result)


@router.get("/panchang", response_model=PanchangResponse)
def get_panchang(
    date_val: date = Query(..., alias="date", description="YYYY-MM-DD"),
    time_val: Optional[time] = Query(default=None, alias="time", description="HH:MM:SS"),
    latitude: float = Query(..., ge=-90.0, le=90.0),
    longitude: float = Query(..., ge=-180.0, le=180.0),
    timezone: Optional[str] = Query(default=None),
    timezone_offset: Optional[float] = Query(default=None, ge=-12.0, le=14.0),
) -> PanchangResponse:
    """GET variant of /api/panchang for convenience."""
    req = PanchangRequest(
        date=date_val,
        time=time_val,
        latitude=latitude,
        longitude=longitude,
        timezone=timezone,
        timezone_offset=timezone_offset,
    )
    return post_panchang(req)


@router.post("/matchmaking", response_model=MatchmakingResponse)
def post_matchmaking(payload: MatchmakingRequest) -> MatchmakingResponse:
    """Compute Ashtakoota Gun Milan (36 points) between two birth charts."""
    bride_args = {
        "birth_date": payload.bride.date_of_birth,
        "birth_time": payload.bride.time_of_birth,
        "latitude": payload.bride.latitude,
        "longitude": payload.bride.longitude,
        "timezone_name": payload.bride.timezone,
        "timezone_offset": payload.bride.timezone_offset,
    }
    groom_args = {
        "birth_date": payload.groom.date_of_birth,
        "birth_time": payload.groom.time_of_birth,
        "latitude": payload.groom.latitude,
        "longitude": payload.groom.longitude,
        "timezone_name": payload.groom.timezone,
        "timezone_offset": payload.groom.timezone_offset,
    }
    result = evaluate_matchmaking(bride=bride_args, groom=groom_args)
    return MatchmakingResponse(**result)


@router.post(
    "/chat",
    response_model=ChatResponse,
    responses={
        200: {
            "description": "Server-Sent Events stream (text/event-stream) when stream=True, or JSON when stream=False."
        }
    },
)
def post_chat(payload: ChatRequest) -> Any:
    """AI Vedic Astrologer chat grounded in the user's Kundli and today's Panchang."""
    bd_dict: Optional[Dict[str, Any]] = (
        payload.birth_details.model_dump() if payload.birth_details is not None else None
    )
    history = (
        [turn.model_dump() for turn in payload.chat_history]
        if payload.chat_history is not None
        else None
    )

    try:
        client = validate_chat_prerequisites(user_id=payload.user_id, birth_details=bd_dict)
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except MissingBirthDetailsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not payload.stream:
        try:
            result = generate_astrologer_chat(
                user_id=payload.user_id,
                message=payload.message,
                birth_details=bd_dict,
                chat_history=history,
                client=client,
            )
            return ChatResponse(**result)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Gemini API error: {exc}") from exc

    return StreamingResponse(
        stream_astrologer_chat(
            user_id=payload.user_id,
            message=payload.message,
            birth_details=bd_dict,
            chat_history=history,
            client=client,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/daily-insight", response_model=DailyInsightResponse)
def post_daily_insight(payload: DailyInsightRequest) -> DailyInsightResponse:
    """Generate a personalized daily horoscope, lucky colour, and lucky number."""
    try:
        result = generate_daily_insight(
            birth_details=payload.birth_details.model_dump(),
            target_date=payload.date,
            language=payload.language,
        )
        return DailyInsightResponse(**result)
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini API error: {exc}") from exc
