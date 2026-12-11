"""Database repository functions for Users, Kundli caching, ChatMessages, and Remedies."""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, time
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.auth import AuthenticatedUser
from app.core.kundli import generate_kundli
from app.db.models import ChatMessage, Remedy, User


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
