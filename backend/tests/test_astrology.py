"""Pytest suite verifying Swiss Ephemeris Lahiri calculations and FastAPI endpoints."""

from __future__ import annotations

from datetime import date, time

import pytest
from fastapi.testclient import TestClient

from app.core.constants import NAKSHATRAS, RASHIS, VIMSHOTTARI_YEARS
from app.core.ephemeris import datetime_to_jd, get_ayanamsa, to_utc_datetime
from app.core.kundli import generate_kundli
from app.core.matchmaking import evaluate_matchmaking
from app.core.panchang import generate_panchang
from app.main import app
from tests.conftest import auth_headers

client = TestClient(app)


def test_lahiri_ayanamsa_precision() -> None:
    """Verify Lahiri Ayanamsa is ~23.72° around 1990-05-15 and ~24.2° around 2025."""
    utc_1990, _ = to_utc_datetime(date(1990, 5, 15), time(5, 0), timezone_offset=0.0)
    jd_1990 = datetime_to_jd(utc_1990)
    ayan_1990 = get_ayanamsa(jd_1990)
    assert 23.70 <= ayan_1990 <= 23.75

    utc_2025, _ = to_utc_datetime(date(2025, 1, 1), time(0, 0), timezone_offset=0.0)
    jd_2025 = datetime_to_jd(utc_2025)
    ayan_2025 = get_ayanamsa(jd_2025)
    assert 24.18 <= ayan_2025 <= 24.25


def test_kundli_structure_and_dasha() -> None:
    """Verify Kundli produces Lagna, 12 houses, 9 Grahas, and contiguous 120-yr Vimshottari Dasha."""
    # Reference chart: 1990-05-15 10:30 IST, New Delhi (28.6139 N, 77.2090 E)
    kundli = generate_kundli(
        birth_date=date(1990, 5, 15),
        birth_time=time(10, 30, 0),
        latitude=28.6139,
        longitude=77.2090,
        timezone_name="Asia/Kolkata",
    )

    assert kundli["metadata"]["ayanamsa"] == "Lahiri (Chitra Paksha)"
    assert kundli["metadata"]["timezone_offset_hours"] == 5.5
    assert 0.0 <= kundli["lagna"]["longitude"] < 360.0

    # 12 houses in sequential Rashi order
    houses = kundli["houses"]
    assert len(houses) == 12
    lagna_rashi_id = kundli["lagna"]["rashi"]["id"]
    for idx, house in enumerate(houses):
        assert house["house_number"] == idx + 1
        expected_rashi_id = ((lagna_rashi_id - 1 + idx) % 12) + 1
        assert house["rashi"]["id"] == expected_rashi_id

    # 9 Grahas
    planets = kundli["planets"]
    expected_names = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu"]
    assert [p["name"] for p in planets] == expected_names

    # Rahu and Ketu must be exactly 180 degrees apart
    rahu = next(p for p in planets if p["name"] == "Rahu")
    ketu = next(p for p in planets if p["name"] == "Ketu")
    diff = abs((ketu["longitude"] - rahu["longitude"]) % 360.0 - 180.0)
    assert diff < 1e-4

    # All planets have valid Rashi, Nakshatra, and house 1..12
    rashi_names = {r["sanskrit"] for r in RASHIS}
    nak_names = {n["name"] for n in NAKSHATRAS}
    for p in planets:
        assert p["rashi"]["sanskrit"] in rashi_names
        assert p["nakshatra"]["name"] in nak_names
        assert 1 <= p["nakshatra"]["pada"] <= 4
        assert 1 <= p["house"] <= 12

    # Sun at 1990-05-15 (sidereal Lahiri) should be in Mesha or Vrishabha (~0° Vrishabha)
    sun = next(p for p in planets if p["name"] == "Sun")
    assert sun["rashi"]["sanskrit"] in {"Mesha", "Vrishabha"}

    # Vimshottari Dasha validation
    dasha = kundli["vimshottari_dasha"]
    assert len(dasha["mahadashas"]) == 9
    moon = next(p for p in planets if p["name"] == "Moon")
    assert dasha["birth_nakshatra"] == moon["nakshatra"]["name"]
    assert dasha["birth_nakshatra_lord"] == moon["nakshatra"]["lord"]
    assert 0.0 <= dasha["balance_at_birth"]["years_decimal"] <= VIMSHOTTARI_YEARS[moon["nakshatra"]["lord"]]

    total_effective = sum(m["effective_years"] for m in dasha["mahadashas"])
    assert 100.0 <= total_effective <= 120.0


def test_panchang_calculations() -> None:
    """Verify Panchang returns valid Vara, Tithi, Nakshatra, Yoga, Karana, and Sunrise/Sunset."""
    panchang = generate_panchang(
        target_date=date(2025, 3, 14),
        target_time=time(6, 30, 0),
        latitude=28.6139,
        longitude=77.2090,
        timezone_name="Asia/Kolkata",
    )

    assert panchang["vara"]["english"] == "Friday"
    assert panchang["vara"]["sanskrit"] == "Shukravara"
    assert 1 <= panchang["tithi"]["number"] <= 30
    assert panchang["tithi"]["paksha"] in {"Shukla Paksha", "Krishna Paksha"}
    assert 1 <= panchang["nakshatra"]["number"] <= 27
    assert 1 <= panchang["yoga"]["number"] <= 27
    assert 1 <= panchang["karana"]["number"] <= 60
    assert panchang["metadata"]["sunrise"] is not None
    assert panchang["metadata"]["sunset"] is not None
    assert panchang["tithi"]["end_time"] is not None
    assert panchang["nakshatra"]["end_time"] is not None


def test_matchmaking_ashtakoota() -> None:
    """Verify Ashtakoota Gun Milan returns all 8 Kootas summing to <= 36 points."""
    bride = {
        "birth_date": date(1994, 8, 20),
        "birth_time": time(14, 15, 0),
        "latitude": 19.0760,
        "longitude": 72.8777,
        "timezone_name": "Asia/Kolkata",
        "timezone_offset": None,
    }
    groom = {
        "birth_date": date(1992, 11, 5),
        "birth_time": time(9, 45, 0),
        "latitude": 28.6139,
        "longitude": 77.2090,
        "timezone_name": "Asia/Kolkata",
        "timezone_offset": None,
    }

    match = evaluate_matchmaking(bride=bride, groom=groom)
    assert match["max_points"] == 36.0
    assert len(match["kootas"]) == 8

    max_sum = sum(k["max_points"] for k in match["kootas"])
    assert max_sum == 36.0

    koota_sum = round(sum(k["points"] for k in match["kootas"]), 2)
    assert koota_sum == match["total_points"]
    assert 0.0 <= match["total_points"] <= 36.0


def test_fastapi_endpoints() -> None:
    """Verify /health, /api/kundli, /api/panchang, and /api/matchmaking HTTP endpoints."""
    headers = auth_headers("astro-test-user")

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["status"] == "ok"

    kundli_resp = client.post(
        "/api/kundli",
        headers=headers,
        json={
            "date_of_birth": "1995-07-22",
            "time_of_birth": "16:40:00",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "timezone": "Asia/Kolkata",
        },
    )
    assert kundli_resp.status_code == 200
    k_data = kundli_resp.json()
    assert len(k_data["houses"]) == 12
    assert len(k_data["planets"]) == 9
    assert k_data["metadata"]["cached"] is False

    kundli_get = client.get(
        "/api/kundli",
        headers=headers,
        params={
            "date_of_birth": "1995-07-22",
            "time_of_birth": "16:40:00",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "timezone_offset": 5.5,
        },
    )
    assert kundli_get.status_code == 200
    assert kundli_get.json()["lagna"]["longitude"] == k_data["lagna"]["longitude"]

    panchang_resp = client.post(
        "/api/panchang",
        headers=headers,
        json={
            "date": "2026-04-14",
            "latitude": 28.6139,
            "longitude": 77.2090,
            "timezone": "Asia/Kolkata",
        },
    )
    assert panchang_resp.status_code == 200
    p_data = panchang_resp.json()
    assert "tithi" in p_data and "nakshatra" in p_data and "yoga" in p_data and "karana" in p_data

    match_resp = client.post(
        "/api/matchmaking",
        headers=headers,
        json={
            "bride": {
                "date_of_birth": "1996-02-10",
                "time_of_birth": "08:20:00",
                "latitude": 28.6139,
                "longitude": 77.2090,
                "timezone": "Asia/Kolkata",
            },
            "groom": {
                "date_of_birth": "1994-11-18",
                "time_of_birth": "21:10:00",
                "latitude": 19.0760,
                "longitude": 72.8777,
                "timezone": "Asia/Kolkata",
            },
        },
    )
    assert match_resp.status_code == 200
    m_data = match_resp.json()
    assert m_data["max_points"] == 36.0
    assert len(m_data["kootas"]) == 8
