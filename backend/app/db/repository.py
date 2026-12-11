"""Database repository functions for Users, Kundli caching, ChatMessages, and Remedies."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser
from app.core.kundli import generate_kundli
from app.db.models import ChatMessage, PaymentOrder, Remedy, User


def compute_kundli_fingerprint(
    birth_date: date,
    birth_time: time,
    latitude: float,
    longitude: float,
    timezone_name: Optional[str],
    timezone_offset: Optional[float],
    house_system: str = "whole_sign",
    use_true_node: bool = False,
) -> str:
    """Compute a deterministic hash representing birth parameters and chart settings."""
    effective_tz_offset = (
        None
        if timezone_name
        else (0.0 if timezone_offset is None else float(timezone_offset))
    )
    payload = {
        "dob": birth_date.isoformat(),
        "tob": birth_time.isoformat(),
        "lat": round(float(latitude), 6),
        "lon": round(float(longitude), 6),
        "tz": timezone_name,
        "tz_offset": effective_tz_offset,
        "house_system": house_system,
        "use_true_node": bool(use_true_node),
    }
    raw = json.dumps(payload, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ensure_user(db: Session, auth_user: AuthenticatedUser) -> User:
    """Fetch an existing User row by ID or create one from JWT claims."""
    user = db.get(User, auth_user.id)
    if user is None:
        user = User(
            id=auth_user.id,
            name=auth_user.name,
            email=auth_user.email,
            phone=auth_user.phone,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    updated = False
    if auth_user.name and not user.name:
        user.name = auth_user.name
        updated = True
    if auth_user.email and not user.email:
        user.email = auth_user.email
        updated = True
    if auth_user.phone and not user.phone:
        user.phone = auth_user.phone
        updated = True

    if updated:
        db.add(user)
        db.commit()
        db.refresh(user)

    return user


def get_or_compute_user_kundli(
    db: Session,
    user: User,
    birth_date: date,
    birth_time: time,
    latitude: float,
    longitude: float,
    timezone_name: Optional[str] = None,
    timezone_offset: Optional[float] = None,
    house_system: str = "whole_sign",
    use_true_node: bool = False,
    reference_datetime: Optional[datetime] = None,
    force_recalculate: bool = False,
) -> Tuple[Dict[str, Any], bool]:
    """Return (kundli_dict, loaded_from_cache) using users.cached_kundli_json."""
    fingerprint = compute_kundli_fingerprint(
        birth_date=birth_date,
        birth_time=birth_time,
        latitude=latitude,
        longitude=longitude,
        timezone_name=timezone_name,
        timezone_offset=timezone_offset,
        house_system=house_system,
        use_true_node=use_true_node,
    )

    if (
        not force_recalculate
        and reference_datetime is None
        and user.cached_kundli_json is not None
        and user.kundli_fingerprint == fingerprint
    ):
        return dict(user.cached_kundli_json), True

    kundli = generate_kundli(
        birth_date=birth_date,
        birth_time=birth_time,
        latitude=latitude,
        longitude=longitude,
        timezone_name=timezone_name,
        timezone_offset=timezone_offset,
        house_system=house_system,
        use_true_node=use_true_node,
        reference_datetime=reference_datetime,
    )

    resolved_offset = float(kundli["metadata"]["timezone_offset_hours"])
    user.dob = birth_date
    user.tob = birth_time
    user.latitude = float(latitude)
    user.longitude = float(longitude)
    user.timezone_offset = resolved_offset
    user.timezone = timezone_name
    user.cached_kundli_json = kundli
    user.kundli_fingerprint = fingerprint

    db.add(user)
    db.commit()
    db.refresh(user)
    return kundli, False


def get_recent_chat_messages(
    db: Session,
    user_id: str,
    limit: int = 10,
) -> List[ChatMessage]:
    """Return the last `limit` chat messages for a user in chronological order."""
    stmt = (
        select(ChatMessage)
        .where(ChatMessage.user_id == user_id)
        .order_by(desc(ChatMessage.created_at), desc(ChatMessage.id))
        .limit(limit)
    )
    rows = list(db.scalars(stmt).all())
    rows.reverse()
    return rows


def save_chat_message(
    db: Session,
    user_id: str,
    role: str,
    content: str,
) -> ChatMessage:
    """Persist a single user or assistant chat message."""
    msg = ChatMessage(user_id=user_id, role=role, content=content)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def save_remedies(
    db: Session,
    user_id: str,
    remedies_data: List[Dict[str, str]],
) -> List[Remedy]:
    """Persist newly suggested Vedic remedies for a user, avoiding exact title duplicates."""
    if not remedies_data:
        return []

    existing_titles = {
        row.strip().lower()
        for row in db.scalars(select(Remedy.title).where(Remedy.user_id == user_id)).all()
    }

    saved: List[Remedy] = []
    for item in remedies_data:
        title = item.get("title", "").strip()[:255]
        description = item.get("description", "").strip()
        if not title or not description:
            continue
        if title.lower() in existing_titles:
            continue
        existing_titles.add(title.lower())
        remedy = Remedy(
            user_id=user_id,
            title=title,
            description=description,
            is_completed=False,
        )
        db.add(remedy)
        saved.append(remedy)

    if saved:
        db.commit()
        for remedy in saved:
            db.refresh(remedy)
    return saved


def list_user_remedies(db: Session, user_id: str) -> List[Remedy]:
    """List all saved remedies for a user ordered by most recent."""
    stmt = (
        select(Remedy)
        .where(Remedy.user_id == user_id)
        .order_by(desc(Remedy.created_at), desc(Remedy.id))
    )
    return list(db.scalars(stmt).all())


def update_remedy_status(
    db: Session,
    user_id: str,
    remedy_id: int,
    is_completed: bool,
) -> Optional[Remedy]:
    """Toggle/update completion state of a user's remedy."""
    stmt = select(Remedy).where(Remedy.id == remedy_id, Remedy.user_id == user_id)
    remedy = db.scalar(stmt)
    if remedy is None:
        return None
    remedy.is_completed = is_completed
    db.add(remedy)
    db.commit()
    db.refresh(remedy)
    return remedy


def _normalize_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def has_active_unlimited_plan(user: User, now: Optional[datetime] = None) -> bool:
    """Return True if the user holds an unexpired time-based pass."""
    expires_at = _normalize_utc(user.plan_expires_at)
    if expires_at is None:
        return False
    ref = now or datetime.now(timezone.utc)
    return expires_at > ref


def has_chat_access(user: User, now: Optional[datetime] = None) -> bool:
    """Return True if user has free/purchased credits or an active unlimited pass."""
    return has_active_unlimited_plan(user, now=now) or user.free_credits > 0


def deduct_chat_credit(db: Session, user: User, now: Optional[datetime] = None) -> User:
    """Deduct 1 chat credit unless user has an active unlimited pass."""
    if has_active_unlimited_plan(user, now=now):
        return user
    if user.free_credits > 0:
        user.free_credits -= 1
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def get_billing_status(user: User, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Return transparent plan and remaining credit summary for a user."""
    ref = now or datetime.now(timezone.utc)
    active_unlimited = has_active_unlimited_plan(user, now=ref)
    expires = _normalize_utc(user.plan_expires_at)
    return {
        "user_id": user.id,
        "free_credits": user.free_credits,
        "plan_name": user.plan_name if (active_unlimited or user.plan_name != "monthly_30d") else "free",
        "plan_expires_at": expires.isoformat() if expires else None,
        "has_active_unlimited_plan": active_unlimited,
        "auto_mandate_enabled": False,
    }


def create_payment_order_record(
    db: Session,
    user_id: str,
    razorpay_order_id: str,
    plan_id: str,
    amount_paise: int,
    currency: str,
    credits_granted: int,
    duration_days: int,
) -> PaymentOrder:
    """Persist a newly created Razorpay order."""
    order = PaymentOrder(
        user_id=user_id,
        razorpay_order_id=razorpay_order_id,
        plan_id=plan_id,
        amount_paise=amount_paise,
        currency=currency,
        credits_granted=credits_granted,
        duration_days=duration_days,
        status="created",
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def fulfill_payment_order(
    db: Session,
    razorpay_order_id: str,
    razorpay_payment_id: str,
) -> Tuple[Optional[PaymentOrder], bool]:
    """Idempotently mark order paid and grant credits or 30-day pass to the user.

    Returns (order_or_none, newly_fulfilled).
    """
    order = db.scalar(
        select(PaymentOrder).where(PaymentOrder.razorpay_order_id == razorpay_order_id)
    )
    if order is None:
        return None, False

    if order.status == "paid":
        return order, False

    user = db.get(User, order.user_id)
    if user is None:
        return None, False

    now = datetime.now(timezone.utc)
    order.status = "paid"
    order.razorpay_payment_id = razorpay_payment_id
    order.paid_at = now

    if order.credits_granted > 0:
        user.free_credits += order.credits_granted
        if not has_active_unlimited_plan(user, now=now):
            user.plan_name = order.plan_id

    if order.duration_days > 0:
        current_exp = _normalize_utc(user.plan_expires_at)
        base = current_exp if (current_exp and current_exp > now) else now
        user.plan_expires_at = base + timedelta(days=order.duration_days)
        user.plan_name = order.plan_id

    db.add(order)
    db.add(user)
    db.commit()
    db.refresh(order)
    db.refresh(user)
    return order, True
