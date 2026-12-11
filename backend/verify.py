"""Standalone verification script for Vedic Astrology calculations and API routes."""

from __future__ import annotations

import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from fastapi.testclient import TestClient

_tmp_dir = tempfile.mkdtemp(prefix="vedic_astro_verify_")
os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'verify.db').as_posix()}"
os.environ["SUPABASE_JWT_SECRET"] = "verify-astrology-secret-key-at-least-32-bytes"
os.environ["JWT_SECRET"] = "verify-astrology-secret-key-at-least-32-bytes"

from app.db.database import init_db  # noqa: E402
from app.main import app  # noqa: E402


def _auth_headers(user_id: str = "verify_astro_user") -> dict[str, str]:
    now = datetime.now(timezone.utc)
    token = jwt.encode(
        {
            "sub": user_id,
            "role": "authenticated",
            "aud": "authenticated",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        os.environ["SUPABASE_JWT_SECRET"],
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def main() -> None:
    init_db()
    client = TestClient(app)
    headers = _auth_headers()

    print("=== 1. Verifying /api/kundli ===")
    kundli_payload = {
        "date_of_birth": "1990-05-15",
        "time_of_birth": "10:30:00",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "timezone": "Asia/Kolkata",
    }
    r_kundli = client.post("/api/kundli", headers=headers, json=kundli_payload)
    assert r_kundli.status_code == 200, r_kundli.text
    k = r_kundli.json()

    print(f"Ayanamsa : {k['metadata']['ayanamsa']} ({k['metadata']['ayanamsa_dms']})")
    print(
        f"Lagna    : {k['lagna']['rashi']['sanskrit']} ({k['lagna']['rashi']['english']}) "
        f"{k['lagna']['rashi']['degree_in_rashi_dms']} | Nakshatra: {k['lagna']['nakshatra']['name']}"
    )
    print("Planets  :")
    for p in k["planets"]:
        retro = " (R)" if p["is_retrograde"] else ""
        print(
            f"  - {p['name']:8s}: House {p['house']:2d} | "
            f"{p['rashi']['sanskrit']:10s} {p['rashi']['degree_in_rashi_dms']} | "
            f"{p['nakshatra']['name']} (Pada {p['nakshatra']['pada']}){retro}"
        )
    bal = k["vimshottari_dasha"]["balance_at_birth"]
    print(f"Dasha Bal: {bal['lord']} ({bal['years']}y {bal['months']}m {bal['days']}d)")

    print("\n=== 2. Verifying /api/panchang ===")
    panchang_payload = {
        "date": "2026-12-10",
        "time": "07:30:00",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "timezone": "Asia/Kolkata",
    }
    r_panchang = client.post("/api/panchang", headers=headers, json=panchang_payload)
    assert r_panchang.status_code == 200, r_panchang.text
    p = r_panchang.json()
    print(f"Vara     : {p['vara']['sanskrit']} ({p['vara']['english']})")
    print(f"Tithi    : {p['tithi']['paksha']} {p['tithi']['name']} (ends {p['tithi']['end_time']})")
    print(
        f"Nakshatra: {p['nakshatra']['name']} Pada {p['nakshatra']['pada']} "
        f"(ends {p['nakshatra']['end_time']})"
    )
    print(f"Yoga     : {p['yoga']['name']} (ends {p['yoga']['end_time']})")
    print(f"Karana   : {p['karana']['name']} [{p['karana']['type']}] (ends {p['karana']['end_time']})")

    print("\n=== 3. Verifying /api/matchmaking ===")
    match_payload = {
        "bride": {
            "date_of_birth": "1994-08-20",
            "time_of_birth": "14:15:00",
            "latitude": 19.0760,
            "longitude": 72.8777,
            "timezone": "Asia/Kolkata",
        },
        "groom": {
            "date_of_birth": "1992-11-05",
            "time_of_birth": "09:45:00",
            "latitude": 28.6139,
            "longitude": 77.2090,
            "timezone": "Asia/Kolkata",
        },
    }
    r_match = client.post("/api/matchmaking", headers=headers, json=match_payload)
    assert r_match.status_code == 200, r_match.text
    m = r_match.json()
    print(f"Total Gun Milan: {m['total_points']} / {m['max_points']} ({m['percentage']}%) -> {m['verdict']}")
    for koota in m["kootas"]:
        print(
            f"  - {koota['koota']:13s}: {koota['points']:4.1f} / {koota['max_points']:4.1f} "
            f"(Bride: {koota['bride_value']} | Groom: {koota['groom_value']})"
        )

    print("\nAll verification checks passed successfully!")


if __name__ == "__main__":
    main()
