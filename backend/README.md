# Vedic Astrology Backend (FastAPI + Swiss Ephemeris + Gemini + PostgreSQL)

Vedic Astrology (Jyotish) backend powered by **FastAPI**, **`pyswisseph`** (Lahiri Ayanamsa), **Google Gemini (`google-genai`)**, **SQLAlchemy 2.0 + Alembic** (PostgreSQL / Supabase), and **JWT Authentication** (compatible with Supabase Auth and Firebase Auth).

## Features

- **`/api/kundli`** (`POST` & `GET`):
  - Sidereal **Lagna (Ascendant)**, **12 house positions**, **9 Grahas**, and **Vimshottari Dasha**.
  - **PostgreSQL Kundli Caching**: Caches `cached_kundli_json` in the `users` table so repeated requests return instantly without recalculation.
- **`/api/panchang`** (`POST` & `GET`):
  - Daily **Vara**, **Tithi**, **Nakshatra**, **Yoga**, **Karana**, **Sunrise/Sunset**, and exact boundary end times.
- **`/api/matchmaking`** (`POST`):
  - **Ashtakoota Gun Milan** (36 points) + **Manglik (Kuja Dosha)** analysis.
- **`/api/chat`** (`POST`, SSE streaming & JSON) & **`/api/chat/history`** (`GET`):
  - AI Vedic Astrologer chat powered by **Google Gemini (`google-genai`)**.
  - Supports independent `input_language` and `output_language` (acting as both astrologer and translator), optional TTS + visemes (`include_tts`), loads the last **10 messages** from `chat_messages`, saves new user & AI messages, and extracts/saves Vedic remedies into `remedies`.
- **`/api/voice-chat`** (`POST`, `multipart/form-data`):
  - Accepts `audio_file` (or text `message`), `input_language` (or `"auto"`), `output_language`, and `user_id`. Transcribes multilingual speech via Gemini multimodal audio, analyzes cached Kundli + Panchang, translates/replies strictly in `output_language`, and synthesizes speech + timestamped lip-sync visemes via **Azure Neural TTS** (or **ElevenLabs Multilingual v2**).
- **`/api/remedies`** (`GET`) & **`/api/remedies/{remedy_id}`** (`PATCH`):
  - View and track completion status of AI-suggested Vedic remedies.
- **`/api/daily-insight`** (`POST`):
  - Personalized daily horoscope, lucky colour, and lucky number grounded in Moon sign and Panchang.
- **JWT Auth Middleware**:
  - Protects all `/api/*` endpoints with `Authorization: Bearer <token>` (supports Supabase HS256/JWKS, Firebase Auth RS256 ID tokens, and HS256 `JWT_SECRET`).

## Setup & Migrations

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Configure DATABASE_URL, SUPABASE_JWT_SECRET / FIREBASE_PROJECT_ID, and GEMINI_API_KEY in .env

# Run Alembic database migrations
alembic upgrade head

# Start API server
uvicorn app.main:app --reload --port 8000
```

Interactive Swagger docs will be available at `http://localhost:8000/docs`.

## Verification & Tests

```powershell
# Run full pytest suite (astronomy, AI chat, JWT auth, DB caching, chat memory, remedies)
pytest -v

# Run standalone verification scripts
python verify.py
python verify_chat.py
python verify_db.py
```
