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
