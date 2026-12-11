"""FastAPI application entrypoint with production safeguards, rate limiting, and logging."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.routes import router as astrology_router
from app.config import get_cors_origins
from app.core.auth import JWTAuthMiddleware
from app.core.logging_config import RequestLoggingMiddleware, configure_logging
from app.core.rate_limit import limiter
from app.db.database import init_db

logger = configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Ensure database tables exist on startup (use Alembic for production migrations)."""
    logger.info("startup_initializing_database")
    init_db()
    yield
    logger.info("shutdown_complete")


app = FastAPI(
    title="Vedic Astrology (Jyotish) API",
    description=(
        "Production Vedic Astrology backend powered by Swiss Ephemeris (pyswisseph, Lahiri Ayanamsa), "
        "Google Gemini AI Astrologer chat/voice, Azure/ElevenLabs TTS visemes, PostgreSQL/SQLAlchemy "
        "persistence, Supabase/Firebase JWT authentication, and transparent Razorpay billing."
    ),
    version="3.0.0",
    lifespan=lifespan,
)

# Rate Limiter
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    logger.warning(
        "validation_error",
        extra={"extra_fields": {"request_id": request_id, "path": request.url.path}},
    )
    return JSONResponse(
        status_code=422,
        content={"detail": exc.errors(), "request_id": request_id},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    logger.exception(
        "unhandled_exception",
        exc_info=exc,
        extra={"extra_fields": {"request_id": request_id, "path": request.url.path}},
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error.", "request_id": request_id},
    )


# Middleware execution order (outermost registered last):
# CORSMiddleware -> RequestLoggingMiddleware -> JWTAuthMiddleware -> FastAPI routes
cors_origins = get_cors_origins()
allow_creds = cors_origins != ["*"]

app.add_middleware(JWTAuthMiddleware, protected_prefix="/api/")
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=allow_creds,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(astrology_router)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Public health check endpoint."""
    return {"status": "ok", "ayanamsa": "Lahiri"}
