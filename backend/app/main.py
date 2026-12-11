"""FastAPI application entrypoint for the Vedic Astrology backend."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as astrology_router
from app.core.auth import JWTAuthMiddleware
from app.db.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Ensure database tables exist on startup (use Alembic for production migrations)."""
    init_db()
    yield


app = FastAPI(
    title="Vedic Astrology (Jyotish) API",
    description=(
        "Vedic Astrology backend powered by Swiss Ephemeris (pyswisseph, Lahiri Ayanamsa), "
        "Google Gemini AI Astrologer chat, PostgreSQL/SQLAlchemy persistence, and "
        "Supabase/Firebase JWT authentication."
    ),
    version="2.0.0",
    lifespan=lifespan,
)

# Register JWTAuthMiddleware inside CORSMiddleware so 401 responses still carry CORS headers.
app.add_middleware(JWTAuthMiddleware, protected_prefix="/api/")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(astrology_router)


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Public health check endpoint."""
    return {"status": "ok", "ayanamsa": "Lahiri"}
