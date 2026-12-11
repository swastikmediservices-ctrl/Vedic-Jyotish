"""Application settings loaded from environment variables and .env file."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_ROOT / ".env"

# Load backend/.env if present without overriding explicitly exported env vars.
load_dotenv(dotenv_path=ENV_FILE, override=False)


def get_gemini_api_key() -> str:
    """Return the configured Gemini API key from environment."""
    return os.getenv("GEMINI_API_KEY", "").strip()


def get_gemini_model() -> str:
    """Return the Gemini model name (defaults to gemini-3.5-flash-lite)."""
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"


def get_database_url() -> str:
    """Return SQLAlchemy database URL (PostgreSQL recommended; defaults to local SQLite)."""
    default_sqlite = f"sqlite:///{(BACKEND_ROOT / 'vedic_jyotish.db').as_posix()}"
    return os.getenv("DATABASE_URL", default_sqlite).strip() or default_sqlite


def get_supabase_jwt_secret() -> str:
    """Return Supabase JWT secret for HS256 token verification."""
    return os.getenv("SUPABASE_JWT_SECRET", "").strip()


def get_supabase_url() -> str:
    """Return Supabase project URL (used to derive JWKS URL if RS256/ES256 is enabled)."""
    return os.getenv("SUPABASE_URL", "").strip().rstrip("/")


def get_firebase_project_id() -> str:
    """Return Firebase Project ID for verifying Firebase Auth ID tokens."""
    return os.getenv("FIREBASE_PROJECT_ID", "").strip()


def get_jwt_secret() -> str:
    """Return generic HS256 JWT secret (fallback for local/custom auth tokens)."""
    return os.getenv("JWT_SECRET", "").strip()


def get_auth_jwks_url() -> str:
    """Return explicit JWKS URL if configured."""
    return os.getenv("AUTH_JWKS_URL", "").strip()
