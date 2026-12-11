"""Transparent Razorpay one-time payment & plan service (no hidden auto-mandates)."""

from __future__ import annotations

import hashlib
import hmac
from typing import Any, Dict, List

import httpx

from app.config import (
    get_razorpay_key_id,
    get_razorpay_key_secret,
    get_razorpay_webhook_secret,
)


class PaymentConfigurationError(RuntimeError):
    """Raised when Razorpay API credentials are missing."""


class InvalidPaymentSignatureError(ValueError):
    """Raised when Razorpay HMAC signature verification fails."""


# Transparent, one-time plans (UPI / Cards / NetBanking) with NO recurring auto-mandates.
BILLING_PLANS: Dict[str, Dict[str, Any]] = {
    "pack_25": {
        "plan_id": "pack_25",
        "title": "25 AI Consultation Pack",
        "description": "One-time pack of 25 AI Vedic Astrologer chat or voice messages. Never expires, no auto-renewal.",
        "amount_paise": 9900,
        "display_price": "₹99",
        "currency": "INR",
        "credits_granted": 25,
        "duration_days": 0,
        "auto_mandate": False,
    },
    "monthly_30d": {
        "plan_id": "monthly_30d",
        "title": "30-Day Unlimited Jyotish Pass",
        "description": "30 days of unlimited AI chat & voice guidance. One-time UPI/card payment with zero hidden auto-mandates.",
        "amount_paise": 29900,
        "display_price": "₹299",
        "currency": "INR",
        "credits_granted": 0,
        "duration_days": 30,
        "auto_mandate": False,
    },
}


def list_billing_plans() -> List[Dict[str, Any]]:
    """Return all available transparent billing plans."""
    return list(BILLING_PLANS.values())


def create_razorpay_order(
    user_id: str,
    plan_id: str,
) -> Dict[str, Any]:
    """Create a one-time Razorpay order via Razorpay Orders API."""
    plan = BILLING_PLANS.get(plan_id)
    if plan is None:
        raise ValueError(f"Unknown plan_id '{plan_id}'. Valid options: {list(BILLING_PLANS)}")

    key_id = get_razorpay_key_id()
    key_secret = get_razorpay_key_secret()
    if not key_id or not key_secret:
        raise PaymentConfigurationError(
            "Razorpay is not configured (set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in .env)."
        )

    receipt = f"vj_{user_id[:16]}_{plan_id}"
    resp = httpx.post(
        "https://api.razorpay.com/v1/orders",
        auth=(key_id, key_secret),
        json={
            "amount": plan["amount_paise"],
            "currency": plan["currency"],
            "receipt": receipt[:40],
            "payment_capture": 1,
            "notes": {
                "user_id": user_id,
                "plan_id": plan_id,
                "auto_mandate": "false",
            },
        },
        timeout=20.0,
    )
    resp.raise_for_status()
    order_data = resp.json()

    return {
        "order_id": order_data["id"],
        "amount_paise": int(order_data["amount"]),
        "currency": str(order_data["currency"]),
        "razorpay_key_id": key_id,
        "plan": plan,
        "auto_mandate": False,
    }


def verify_razorpay_webhook_signature(raw_body: bytes, signature_header: str) -> None:
    """Verify Razorpay X-Razorpay-Signature HMAC-SHA256 against raw webhook body."""
    secret = get_razorpay_webhook_secret() or get_razorpay_key_secret()
    if not secret:
        raise PaymentConfigurationError(
            "RAZORPAY_WEBHOOK_SECRET or RAZORPAY_KEY_SECRET is not configured."
        )
    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, signature_header.strip()):
        raise InvalidPaymentSignatureError("Invalid Razorpay webhook signature.")


def verify_razorpay_payment_signature(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> None:
    """Verify Razorpay client checkout signature HMAC-SHA256(order_id|payment_id)."""
    secret = get_razorpay_key_secret()
    if not secret:
        raise PaymentConfigurationError("RAZORPAY_KEY_SECRET is not configured.")
    msg = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, razorpay_signature.strip()):
        raise InvalidPaymentSignatureError("Invalid Razorpay payment signature.")
