"""Tests for free credits, Razorpay one-time orders & webhooks, SlowAPI rate limiting, and Alembic 0002."""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.core.rate_limit import limiter
from app.db.database import create_db_engine, get_session_factory
from app.db.models import User
from app.main import app
from app.services import ai_astrologer, payments
from tests.conftest import auth_headers

client = TestClient(app)

SAMPLE_BIRTH_DETAILS: Dict[str, Any] = {
    "date_of_birth": "1990-05-15",
    "time_of_birth": "10:30:00",
    "latitude": 28.6139,
    "longitude": 77.2090,
    "timezone": "Asia/Kolkata",
}


class _SimpleChatModels:
    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        return SimpleNamespace(text="Namaste! Focus on steady clarity today.")


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    limiter.reset()


def test_alembic_0002_creates_credits_and_payment_orders(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify Alembic migrations up to head include free_credits and payment_orders."""
    db_file = tmp_path / "alembic_prod.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    backend_dir = Path(__file__).resolve().parent.parent
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(cfg, "head")

    engine = create_db_engine(db_url)
    insp = inspect(engine)
    assert "payment_orders" in insp.get_table_names()
    user_cols = {c["name"] for c in insp.get_columns("users")}
    assert {"free_credits", "plan_name", "plan_expires_at"}.issubset(user_cols)


def test_free_credits_enforcement_and_402(monkeypatch: pytest.MonkeyPatch) -> None:
    """New users start with 5 free credits; exhausting them returns HTTP 402 Payment Required."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("CHAT_RATE_LIMIT", "100/minute")
    monkeypatch.setattr(
        ai_astrologer,
        "_create_gemini_client",
        lambda client=None: SimpleNamespace(models=_SimpleChatModels()),
    )

    headers = auth_headers("credit_user_1")

    # Initial billing status -> 5 free credits, no auto-mandates
    status_resp = client.get("/api/billing/status", headers=headers)
    assert status_resp.status_code == 200
    assert status_resp.json()["free_credits"] == 5
    assert status_resp.json()["auto_mandate_enabled"] is False

    # Use all 5 free credits
    for idx in range(5):
        resp = client.post(
            "/api/chat",
            headers=headers,
            json={
                "birth_details": SAMPLE_BIRTH_DETAILS if idx == 0 else None,
                "message": f"Question #{idx + 1}",
                "stream": False,
            },
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["remaining_credits"] == 4 - idx

    # 6th call must be blocked with 402 Payment Required
    blocked = client.post(
        "/api/chat",
        headers=headers,
        json={"message": "One more question?", "stream": False},
    )
    assert blocked.status_code == 402
    assert blocked.json()["detail"]["free_credits"] == 0


def test_razorpay_order_and_webhook_fulfillment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify /api/payments/create-order and HMAC-verified /api/payments/verify-webhook."""
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_key_123")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "rzp_test_secret_456")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "rzp_webhook_secret_789")

    # Public billing plans catalog
    plans_resp = client.get("/api/billing/plans")
    assert plans_resp.status_code == 200
    plans = plans_resp.json()
    assert {p["plan_id"] for p in plans} == {"pack_25", "monthly_30d"}
    assert all(p["auto_mandate"] is False for p in plans)

    # Mock Razorpay /v1/orders REST API
    monkeypatch.setattr(
        payments.httpx,
        "post",
        lambda *args, **kwargs: SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "id": "order_RZP_001",
                "amount": 9900,
                "currency": "INR",
            },
        ),
    )

    headers = auth_headers("payer_user_1")
    order_resp = client.post(
        "/api/payments/create-order",
        headers=headers,
        json={"plan_id": "pack_25"},
    )
    assert order_resp.status_code == 200, order_resp.text
    order_data = order_resp.json()
    assert order_data["order_id"] == "order_RZP_001"
    assert order_data["auto_mandate"] is False

    # Prepare Razorpay webhook payload
    webhook_body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_RZP_999",
                        "order_id": "order_RZP_001",
                    }
                }
            },
        }
    ).encode("utf-8")

    # Bad signature -> 400
    bad_wh = client.post(
        "/api/payments/verify-webhook",
        content=webhook_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": "invalid-signature",
        },
    )
    assert bad_wh.status_code == 400

    # Valid HMAC-SHA256 webhook signature -> grants +25 credits (5 + 25 = 30)
    valid_sig = hmac.new(
        b"rzp_webhook_secret_789", webhook_body, hashlib.sha256
    ).hexdigest()
    good_wh = client.post(
        "/api/payments/verify-webhook",
        content=webhook_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": valid_sig,
        },
    )
    assert good_wh.status_code == 200, good_wh.text
    assert good_wh.json()["status"] == "fulfilled"
    assert good_wh.json()["billing_status"]["free_credits"] == 30

    # Idempotent replay -> already_processed, credits stay 30
    replay_wh = client.post(
        "/api/payments/verify-webhook",
        content=webhook_body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": valid_sig,
        },
    )
    assert replay_wh.status_code == 200
    assert replay_wh.json()["status"] == "already_processed"
    assert replay_wh.json()["billing_status"]["free_credits"] == 30

    # Also test 30-day unlimited pass checkout signature flow
    monkeypatch.setattr(
        payments.httpx,
        "post",
        lambda *args, **kwargs: SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"id": "order_RZP_002", "amount": 29900, "currency": "INR"},
        ),
    )
    order2 = client.post(
        "/api/payments/create-order",
        headers=headers,
        json={"plan_id": "monthly_30d"},
    )
    assert order2.status_code == 200

    checkout_sig = hmac.new(
        b"rzp_test_secret_456",
        b"order_RZP_002|pay_RZP_888",
        hashlib.sha256,
    ).hexdigest()
    verify2 = client.post(
        "/api/payments/verify-webhook",
        headers=headers,
        json={
            "razorpay_order_id": "order_RZP_002",
            "razorpay_payment_id": "pay_RZP_888",
            "razorpay_signature": checkout_sig,
        },
    )
    assert verify2.status_code == 200, verify2.text
    bs = verify2.json()["billing_status"]
    assert bs["has_active_unlimited_plan"] is True
    assert bs["plan_name"] == "monthly_30d"

    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        u = db.get(User, "payer_user_1")
        assert u is not None and u.plan_expires_at is not None


def test_slowapi_rate_limiting_and_request_id_header(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify SlowAPI enforces CHAT_RATE_LIMIT (429) and responses include X-Request-ID."""
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("CHAT_RATE_LIMIT", "2/minute")
    monkeypatch.setattr(
        ai_astrologer,
        "_create_gemini_client",
        lambda client=None: SimpleNamespace(models=_SimpleChatModels()),
    )

    headers = auth_headers("ratelimit_user")
    r1 = client.post(
        "/api/chat",
        headers=headers,
        json={"birth_details": SAMPLE_BIRTH_DETAILS, "message": "Hi 1", "stream": False},
    )
    assert r1.status_code == 200
    assert "x-request-id" in r1.headers

    r2 = client.post(
        "/api/chat",
        headers=headers,
        json={"message": "Hi 2", "stream": False},
    )
    assert r2.status_code == 200

    r3 = client.post(
        "/api/chat",
        headers=headers,
        json={"message": "Hi 3", "stream": False},
    )
    assert r3.status_code == 429
