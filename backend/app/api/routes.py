"""FastAPI endpoints protected by JWTAuthMiddleware, credit enforcement, and SlowAPI rate limits."""

import json
from datetime import date, time
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.config import get_chat_rate_limit
from app.core.auth import AuthenticatedUser, get_current_user
from app.core.matchmaking import evaluate_matchmaking
from app.core.panchang import generate_panchang
from app.core.rate_limit import limiter
from app.db.database import get_db
from app.db.models import User
from app.db.repository import (
    create_payment_order_record,
    ensure_user,
    fulfill_payment_order,
    get_billing_status,
    get_or_compute_user_kundli,
    get_recent_chat_messages,
    list_user_remedies,
    update_remedy_status,
)
from app.schemas import (
    BillingPlanResponse,
    BillingStatusResponse,
    BirthDetails,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    CreateOrderRequest,
    CreateOrderResponse,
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
    VerifyPaymentResponse,
    VerifyWebhookPayload,
    VoiceChatResponse,
)
from app.services.ai_astrologer import (
    GeminiNotConfiguredError,
    InsufficientCreditsError,
    MissingBirthDetailsError,
    generate_astrologer_chat,
    generate_daily_insight,
    prepare_chat_session,
    run_voice_chat,
    stream_astrologer_chat,
)
from app.services.payments import (
    InvalidPaymentSignatureError,
    PaymentConfigurationError,
    create_razorpay_order,
    list_billing_plans,
    verify_razorpay_payment_signature,
    verify_razorpay_webhook_signature,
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
        },
        402: {"description": "Free chat credits exhausted; purchase pack or pass."},
        429: {"description": "Rate limit exceeded."},
    },
)
@limiter.limit(get_chat_rate_limit)
def post_chat(
    request: Request,
    response: Response,
    payload: ChatRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Any:
    """AI Vedic Astrologer chat with credit checks, SlowAPI rate limiting, and DB memory."""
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
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=402,
            detail={
                "message": str(exc),
                "free_credits": 0,
                "upgrade_url": "/api/billing/plans",
            },
        ) from exc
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
@limiter.limit(get_chat_rate_limit)
async def post_voice_chat(
    request: Request,
    response: Response,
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
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=402,
            detail={
                "message": str(exc),
                "free_credits": 0,
                "upgrade_url": "/api/billing/plans",
            },
        ) from exc
    except (MissingBirthDetailsError, ValueError) as exc:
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


# --- Transparent Billing & Razorpay Payment Endpoints ---


@router.get("/billing/plans", response_model=List[BillingPlanResponse])
def get_billing_plans() -> List[BillingPlanResponse]:
    """List transparent one-time question packs and 30-day pass (no auto-mandates)."""
    return [BillingPlanResponse(**plan) for plan in list_billing_plans()]


@router.get("/billing/status", response_model=BillingStatusResponse)
def get_user_billing_status(
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BillingStatusResponse:
    """Return remaining credits and current plan status for the authenticated user."""
    user = ensure_user(db, current_user)
    return BillingStatusResponse(**get_billing_status(user))


@router.post("/payments/create-order", response_model=CreateOrderResponse)
def post_create_order(
    payload: CreateOrderRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CreateOrderResponse:
    """Create a one-time Razorpay order (UPI/Card) for a question pack or 30-day pass."""
    user = ensure_user(db, current_user)
    try:
        order = create_razorpay_order(user_id=user.id, plan_id=payload.plan_id)
    except PaymentConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Razorpay order creation failed: {exc}") from exc

    plan = order["plan"]
    create_payment_order_record(
        db=db,
        user_id=user.id,
        razorpay_order_id=order["order_id"],
        plan_id=plan["plan_id"],
        amount_paise=order["amount_paise"],
        currency=order["currency"],
        credits_granted=plan["credits_granted"],
        duration_days=plan["duration_days"],
    )
    return CreateOrderResponse(
        order_id=order["order_id"],
        amount_paise=order["amount_paise"],
        currency=order["currency"],
        razorpay_key_id=order["razorpay_key_id"],
        plan=BillingPlanResponse(**plan),
        auto_mandate=False,
    )


@router.post("/payments/verify-webhook", response_model=VerifyPaymentResponse)
async def post_verify_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> VerifyPaymentResponse:
    """Verify Razorpay webhook (X-Razorpay-Signature) or signed checkout payment and credit user."""
    raw_body = await request.body()
    webhook_sig = request.headers.get("x-razorpay-signature", "").strip()

    if webhook_sig:
        try:
            verify_razorpay_webhook_signature(raw_body=raw_body, signature_header=webhook_sig)
        except PaymentConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except InvalidPaymentSignatureError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        try:
            event_body = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Invalid JSON webhook body.") from exc

        event_name = str(event_body.get("event", ""))
        if event_name not in {"payment.captured", "order.paid"}:
            return VerifyPaymentResponse(status="ignored", order_id="")

        payment_entity = (
            event_body.get("payload", {}).get("payment", {}).get("entity", {})
        )
        order_entity = event_body.get("payload", {}).get("order", {}).get("entity", {})
        order_id = str(payment_entity.get("order_id") or order_entity.get("id") or "")
        payment_id = str(payment_entity.get("id") or "")
        if not order_id or not payment_id:
            raise HTTPException(status_code=400, detail="Webhook missing order_id or payment_id.")
    else:
        # Authenticated client-side checkout signature verification
        auth_user = getattr(request.state, "user", None)
        if auth_user is None:
            raise HTTPException(status_code=401, detail="Authentication required.")
        try:
            parsed = VerifyWebhookPayload.model_validate_json(raw_body)
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"Invalid verification payload: {exc}") from exc

        try:
            verify_razorpay_payment_signature(
                razorpay_order_id=parsed.razorpay_order_id,
                razorpay_payment_id=parsed.razorpay_payment_id,
                razorpay_signature=parsed.razorpay_signature,
            )
        except PaymentConfigurationError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except InvalidPaymentSignatureError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        order_id = parsed.razorpay_order_id
        payment_id = parsed.razorpay_payment_id

    order, newly_fulfilled = fulfill_payment_order(
        db=db,
        razorpay_order_id=order_id,
        razorpay_payment_id=payment_id,
    )
    if order is None:
        raise HTTPException(status_code=404, detail=f"Payment order '{order_id}' not found.")

    user = db.get(User, order.user_id)
    billing_status = BillingStatusResponse(**get_billing_status(user)) if user else None
    return VerifyPaymentResponse(
        status="fulfilled" if newly_fulfilled else "already_processed",
        order_id=order.razorpay_order_id,
        plan_id=order.plan_id,
        billing_status=billing_status,
    )
