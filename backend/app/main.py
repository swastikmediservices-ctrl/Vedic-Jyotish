"""FastAPI application entrypoint for the Vedic Astrology backend."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as astrology_router

app = FastAPI(
    title="Vedic Astrology (Jyotish) API",
    description=(
        "Offline-capable Vedic Astrology backend powered by Swiss Ephemeris (pyswisseph) "
        "with Lahiri Ayanamsa. Provides Kundli, Vimshottari Dasha, Daily Panchang, "
        "and Ashtakoota Gun Milan matchmaking."
    ),
    version="1.0.0",
)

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
    """Health check endpoint."""
    return {"status": "ok", "ayanamsa": "Lahiri"}
