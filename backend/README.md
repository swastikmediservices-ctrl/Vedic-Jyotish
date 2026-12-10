# Vedic Astrology Backend (FastAPI + Swiss Ephemeris)

Offline-capable Vedic Astrology (Jyotish) backend powered by **FastAPI** and **`pyswisseph`** configured with **Lahiri (Chitra Paksha) Ayanamsa**. No paid third-party astrology APIs are used.

## Features

- **`/api/kundli`** (`POST` & `GET`):
  - Sidereal **Lagna (Ascendant)** and **12 house positions** (supports `whole_sign`, `equal`, `placidus`, `sripati`).
  - **9 Grahas** (`Sun`, `Moon`, `Mars`, `Mercury`, `Jupiter`, `Venus`, `Saturn`, `Rahu`, `Ketu`) with degrees, retrograde status, **Rashi**, **Nakshatra + Pada**, and house placement.
  - **Vimshottari Dasha** (120-year Mahadasha & Antardasha timeline, birth balance, and current active periods).
- **`/api/panchang`** (`POST` & `GET`):
  - Daily **Vara**, **Tithi** (with Paksha), **Nakshatra** (+ Pada), **Yoga**, **Karana**, **Sunrise/Sunset**, and exact boundary end times.
- **`/api/matchmaking`** (`POST`):
  - **Ashtakoota Gun Milan** (36 points across Varna, Vashya, Tara, Yoni, Graha Maitri, Gana, Bhakoot, and Nadi) plus **Manglik (Kuja Dosha)** analysis.
- **`/api/chat`** (`POST`, SSE streaming & JSON):
  - AI Vedic Astrologer chat powered by **Google Gemini (`google-genai`)**. Automatically computes/caches the user's Kundli and today's Panchang into the system prompt, mirrors Hindi/Hinglish/English, and streams responses via Server-Sent Events (`text/event-stream`).
- **`/api/daily-insight`** (`POST`):
  - Personalized daily horoscope, lucky colour, lucky number, and practical tip grounded in the user's Moon sign and current Panchang.

## Setup & Run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Add your GEMINI_API_KEY in .env (default model: gemini-3.5-flash-lite)
uvicorn app.main:app --reload --port 8000
```

Interactive Swagger docs will be available at `http://localhost:8000/docs`.

## Verification & Tests

```powershell
# Run pytest suite
pytest -v

# Run standalone verification script
python verify.py
```
