"""FastAPI endpoints protected by JWTAuthMiddleware."""

from __future__ import annotations

from datetime import date, time
import json
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.matchmaking import evaluate_matchmaking
from app.core.panchang import generate_panchang
from app.db.database import get_db
from app.db.repository import (
    ensure_user,
    get_or_compute_user_kundli,
    get_recent_chat_messages,
    list_user_remedies,
    update_remedy_status,
)
from app.schemas import (
    BirthDetails,
    ChatMessageResponse,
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
    RemedyItemResponse,
    RemedyUpdateRequest,
    VoiceChatResponse,
)
from app.services.ai_astrologer import (
    GeminiNotConfiguredError,
    MissingBirthDetailsError,
    generate_astrologer_chat,
    generate_daily_insight,
    prepare_chat_session,
    run_voice_chat,
    stream_astrologer_chat,
)

router = APIRouter(prefix="/api", tags=["Vedic Astrology"])


@router.post("/kundli", response_model=KundliResponse)
def post_kundli(
    payload: KundliRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> KundliResponse:
    """Compute (or return DB-cached) Vedic Kundli for the authenticated user."""
    user = ensure_user(db, current_user)
    result, from_cache = get_or_compute_user_kundli(
        db=db,
        user=user,
        birth_date=payload.date_of_birth,
        birth_time=payload.time_of_birth,
        latitude=payload.latitude,
        longitude=payload.longitude,
        timezone_name=payload.timezone,
        timezone_offset=payload.timezone_offset,
        house_system=payload.house_system,
        use_true_node=payload.use_true_node,
        reference_datetime=payload.reference_datetime,
        force_recalculate=payload.force_recalculate,
    )
    result_copy = dict(result)
    meta_copy = dict(result_copy.get("metadata", {}))
    meta_copy["cached"] = from_cache
    result_copy["metadata"] = meta_copy
    return KundliResponse(**result_copy)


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
    force_recalculate: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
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
        force_recalculate=force_recalculate,
    )
    return post_kundli(req, current_user=current_user, db=db)


@router.post("/panchang", response_model=PanchangResponse)
def post_panchang(
    payload: PanchangRequest,
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> PanchangResponse:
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
    _current_user: AuthenticatedUser = Depends(get_current_user),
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
    return post_panchang(req, _current_user=_current_user)


@router.post("/matchmaking", response_model=MatchmakingResponse)
def post_matchmaking(
    payload: MatchmakingRequest,
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> MatchmakingResponse:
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
def post_chat(
    payload: ChatRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Any:
    """AI Vedic Astrologer chat with DB conversation memory (last 10 messages) and remedy extraction."""
    if payload.user_id and payload.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="user_id in request body does not match authenticated token subject.",
        )

    bd_dict: Optional[Dict[str, Any]] = (
        payload.birth_details.model_dump() if payload.birth_details is not None else None
    )
    explicit_history = (
        [turn.model_dump() for turn in payload.chat_history]
        if payload.chat_history is not None
        else None
    )

    try:
        prepared = prepare_chat_session(
            db=db,
            auth_user=current_user,
            birth_details=bd_dict,
            explicit_chat_history=explicit_history,
        )
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except MissingBirthDetailsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not payload.stream:
        try:
            result = generate_astrologer_chat(
                db=db,
                prepared=prepared,
                message=payload.message,
                input_language=payload.input_language,
                output_language=payload.output_language,
                include_tts=payload.include_tts,
            )
            return ChatResponse(**result)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Gemini API error: {exc}") from exc

    return StreamingResponse(
        stream_astrologer_chat(
            db=db,
            prepared=prepared,
            message=payload.message,
            input_language=payload.input_language,
            output_language=payload.output_language,
            include_tts=payload.include_tts,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/voice-chat", response_model=VoiceChatResponse)
async def post_voice_chat(
    audio_file: Optional[UploadFile] = File(default=None),
    message: Optional[str] = Form(default=None),
    input_language: str = Form(default="auto"),
    output_language: str = Form(default="en-US"),
    user_id: Optional[str] = Form(default=None),
    birth_details_json: Optional[str] = Form(default=None),
    include_tts: bool = Form(default=True),
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VoiceChatResponse:
    """Multilingual voice chat: transcribe speech -> Kundli reply in output_language -> TTS + visemes."""
    if user_id and user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="user_id in form data does not match authenticated token subject.",
        )

    bd_dict: Optional[Dict[str, Any]] = None
    if birth_details_json and birth_details_json.strip():
        try:
            bd_model = BirthDetails.model_validate(json.loads(birth_details_json))
            bd_dict = bd_model.model_dump()
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Invalid birth_details_json: {exc}") from exc

    audio_bytes: Optional[bytes] = None
    audio_mime = "audio/mp4"
    if audio_file is not None:
        audio_bytes = await audio_file.read()
        if audio_file.content_type:
            audio_mime = audio_file.content_type

    if not audio_bytes and not (message and message.strip()):
        raise HTTPException(
            status_code=400,
            detail="Provide either a non-empty audio_file or text message.",
        )

    try:
        result = run_voice_chat(
            db=db,
            auth_user=current_user,
            audio_bytes=audio_bytes,
            audio_mime_type=audio_mime,
            message=message,
            input_language=input_language,
            output_language=output_language,
            birth_details=bd_dict,
            include_tts=include_tts,
        )
        return VoiceChatResponse(**result)
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except MissingBirthDetailsError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Voice chat processing error: {exc}") from exc


@router.get("/chat/history", response_model=List[ChatMessageResponse])
def get_chat_history(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[ChatMessageResponse]:
    """Fetch recent persisted chat messages for the authenticated user."""
    ensure_user(db, current_user)
    rows = get_recent_chat_messages(db=db, user_id=current_user.id, limit=limit)
    return [
        ChatMessageResponse(
            id=row.id,
            role=row.role,  # type: ignore[arg-type]
            content=row.content,
            created_at=row.created_at,
        )
        for row in rows
    ]


@router.get("/remedies", response_model=List[RemedyItemResponse])
def get_remedies(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[RemedyItemResponse]:
    """List Vedic remedies extracted from AI Astrologer conversations for the user."""
    ensure_user(db, current_user)
    rows = list_user_remedies(db=db, user_id=current_user.id)
    return [
        RemedyItemResponse(
            id=r.id,
            title=r.title,
            description=r.description,
            is_completed=r.is_completed,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.patch("/remedies/{remedy_id}", response_model=RemedyItemResponse)
def patch_remedy(
    remedy_id: int,
    payload: RemedyUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RemedyItemResponse:
    """Mark a saved Vedic remedy as completed or incomplete."""
    ensure_user(db, current_user)
    updated = update_remedy_status(
        db=db,
        user_id=current_user.id,
        remedy_id=remedy_id,
        is_completed=payload.is_completed,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Remedy not found.")
    return RemedyItemResponse(
        id=updated.id,
        title=updated.title,
        description=updated.description,
        is_completed=updated.is_completed,
        created_at=updated.created_at,
    )


@router.post("/daily-insight", response_model=DailyInsightResponse)
def post_daily_insight(
    payload: DailyInsightRequest,
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> DailyInsightResponse:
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
