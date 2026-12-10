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

## Setup & Run

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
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
