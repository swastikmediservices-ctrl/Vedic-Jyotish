"""SlowAPI rate limiting configuration keyed by authenticated user or client IP."""

from __future__ import annotations

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address


def rate_limit_key(request: Request) -> str:
    """Rate-limit per authenticated user ID when available, otherwise by client IP."""
    user = getattr(request.state, "user", None)
    if user is not None and getattr(user, "id", None):
        return f"user:{user.id}"
    return get_remote_address(request)


limiter = Limiter(key_func=rate_limit_key)
