"""JWT authentication middleware compatible with Supabase Auth and Firebase Auth tokens."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

import jwt
from fastapi import Depends, HTTPException, Request, status
from jwt import InvalidTokenError, PyJWKClient
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import (
    get_auth_jwks_url,
    get_firebase_project_id,
    get_jwt_secret,
    get_supabase_jwt_secret,
    get_supabase_url,
)

FIREBASE_JWKS_URL = (
    "https://www.googleapis.com/service_accounts/v1/jwk/"
    "securetoken@system.gserviceaccount.com"
)

_JWKS_CLIENT_CACHE: Dict[str, PyJWKClient] = {}


class AuthenticationError(Exception):
    """Raised when a Bearer JWT is missing, malformed, expired, or fails verification."""


@dataclass(frozen=True)
class AuthenticatedUser:
    """Verified identity extracted from a Supabase, Firebase, or custom JWT."""

    id: str
    email: Optional[str] = None
    phone: Optional[str] = None
    name: Optional[str] = None
    provider: str = "jwt"


def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    if jwks_url not in _JWKS_CLIENT_CACHE:
        _JWKS_CLIENT_CACHE[jwks_url] = PyJWKClient(
            jwks_url,
            cache_jwk_set=True,
            lifespan=3600,
        )
    return _JWKS_CLIENT_CACHE[jwks_url]


def _resolve_jwks_url(unverified_claims: Dict[str, Any]) -> tuple[str, Optional[str], Optional[str]]:
    """Resolve (jwks_url, expected_audience, expected_issuer) for RS256/ES256 tokens."""
    explicit_jwks = get_auth_jwks_url()
    if explicit_jwks:
        return explicit_jwks, None, None

    issuer = str(unverified_claims.get("iss", ""))
    firebase_project_id = get_firebase_project_id()
    supabase_url = get_supabase_url()

    if firebase_project_id and (
        issuer == f"https://securetoken.google.com/{firebase_project_id}"
        or not supabase_url
    ):
        return (
            FIREBASE_JWKS_URL,
            firebase_project_id,
            f"https://securetoken.google.com/{firebase_project_id}",
        )

    if supabase_url:
        return f"{supabase_url}/auth/v1/.well-known/jwks.json", None, None

    raise AuthenticationError(
        "Asymmetric JWT received, but neither AUTH_JWKS_URL, SUPABASE_URL, nor FIREBASE_PROJECT_ID is configured."
    )


def verify_jwt_token(token: str) -> AuthenticatedUser:
    """Verify a Supabase Auth, Firebase Auth, or HS256 JWT and return AuthenticatedUser."""
    try:
        header = jwt.get_unverified_header(token)
    except InvalidTokenError as exc:
        raise AuthenticationError(f"Invalid JWT header: {exc}") from exc

    alg = str(header.get("alg", "")).upper()
    if not alg or alg == "NONE":
        raise AuthenticationError("Unsupported or missing JWT signing algorithm.")

    try:
        if alg.startswith("HS"):
            secret = get_supabase_jwt_secret() or get_jwt_secret()
            if not secret:
                raise AuthenticationError(
                    "HS256 JWT secret is not configured (set SUPABASE_JWT_SECRET or JWT_SECRET)."
                )
            claims = jwt.decode(
                token,
                secret,
                algorithms=[alg],
                options={"verify_aud": False},
            )
        else:
            unverified_claims = jwt.decode(
                token,
                options={"verify_signature": False, "verify_exp": False},
            )
            jwks_url, expected_aud, expected_iss = _resolve_jwks_url(unverified_claims)
            jwk_client = _get_jwk_client(jwks_url)
            signing_key = jwk_client.get_signing_key_from_jwt(token)

            decode_kwargs: Dict[str, Any] = {
                "algorithms": [alg],
                "options": {"verify_aud": bool(expected_aud)},
            }
            if expected_aud:
                decode_kwargs["audience"] = expected_aud
            if expected_iss:
                decode_kwargs["issuer"] = expected_iss

            claims = jwt.decode(token, signing_key.key, **decode_kwargs)
    except AuthenticationError:
        raise
    except InvalidTokenError as exc:
        raise AuthenticationError(f"JWT verification failed: {exc}") from exc
    except Exception as exc:
        raise AuthenticationError(f"Token validation error: {exc}") from exc

    user_id = claims.get("sub") or claims.get("user_id")
    if not user_id or not isinstance(user_id, str):
        raise AuthenticationError("JWT missing required 'sub' (user id) claim.")

    user_metadata = claims.get("user_metadata")
    if not isinstance(user_metadata, dict):
        user_metadata = {}

    name = (
        claims.get("name")
        or user_metadata.get("full_name")
        or user_metadata.get("name")
    )
    email = claims.get("email")
    phone = claims.get("phone") or claims.get("phone_number")

    issuer = str(claims.get("iss", ""))
    if issuer.startswith("https://securetoken.google.com/"):
        provider = "firebase"
    elif "supabase" in issuer or claims.get("role") == "authenticated":
        provider = "supabase"
    else:
        provider = "jwt"

    return AuthenticatedUser(
        id=user_id,
        email=email,
        phone=phone,
        name=name,
        provider=provider,
    )


class JWTAuthMiddleware:
    """Pure ASGI middleware protecting all /api/* endpoints without buffering SSE streams."""

    def __init__(self, app: ASGIApp, protected_prefix: str = "/api/") -> None:
        self.app = app
        self.protected_prefix = protected_prefix

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "").upper()

        headers = {
            k.decode("latin1").lower(): v.decode("latin1")
            for k, v in scope.get("headers", [])
        }

        # Allow CORS preflight, non-/api/* endpoints, public billing catalog,
        # and server-to-server Razorpay webhooks carrying X-Razorpay-Signature.
        is_razorpay_webhook = (
            path == "/api/payments/verify-webhook"
            and method == "POST"
            and "x-razorpay-signature" in headers
        )
        is_public_billing_catalog = path == "/api/billing/plans" and method == "GET"

        if (
            method == "OPTIONS"
            or is_razorpay_webhook
            or is_public_billing_catalog
            or not (path.startswith(self.protected_prefix) or path == self.protected_prefix.rstrip("/"))
        ):
            await self.app(scope, receive, send)
            return

        auth_header = headers.get("authorization", "")

        if not auth_header.startswith("Bearer "):
            await self._send_unauthorized(send, "Missing or invalid Authorization Bearer token.")
            return

        token = auth_header[len("Bearer ") :].strip()
        if not token:
            await self._send_unauthorized(send, "Empty Bearer token.")
            return

        try:
            auth_user = verify_jwt_token(token)
        except AuthenticationError as exc:
            await self._send_unauthorized(send, str(exc))
            return

        state = scope.setdefault("state", {})
        state["user"] = auth_user
        await self.app(scope, receive, send)

    @staticmethod
    async def _send_unauthorized(send: Send, detail: str) -> None:
        body = json.dumps({"detail": detail}).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"www-authenticate", b"Bearer"),
                    (b"content-length", str(len(body)).encode("latin1")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})


def get_current_user(request: Request) -> AuthenticatedUser:
    """FastAPI dependency returning the authenticated user attached by JWTAuthMiddleware."""
    user = getattr(request.state, "user", None)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
