"""Kundli (Birth Chart) and Vimshottari Dasha calculations."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.core.constants import (
    DAYS_PER_DASHA_YEAR,
    NAKSHATRA_SPAN,
    RASHIS,
    VIMSHOTTARI_ORDER,
    VIMSHOTTARI_TOTAL_YEARS,
)
from app.core.ephemeris import (
    calculate_all_planets,
    calculate_houses_and_lagna,
    datetime_to_jd,
    format_dms,
    get_ayanamsa,
    get_nakshatra_info,
    get_rashi_info,
    normalize_angle,
    to_utc_datetime,
)


def _years_to_ymd(years_float: float) -> Dict[str, int]:
    """Convert decimal years (365.25 days/yr) to approximate years, months, days."""
    total_days = max(0, int(round(years_float * DAYS_PER_DASHA_YEAR)))
    yrs = total_days // 365
    rem_days = total_days % 365
    months = rem_days // 30
    days = rem_days % 30
    return {"years": yrs, "months": months, "days": days}


def _assign_house(
    planet_lon: float,
    planet_rashi_id: int,
    lagna_rashi_id: int,
    cusps: List[float],
    house_system: str,
) -> int:
    """Determine 1-based house number (1..12) for a planet."""
    if house_system == "whole_sign":
        return ((planet_rashi_id - lagna_rashi_id) % 12) + 1

    lon = normalize_angle(planet_lon)
    for idx in range(12):
        start = cusps[idx]
        end = cusps[(idx + 1) % 12]
        span = (end - start) % 360.0
        rel = (lon - start) % 360.0
        if rel < span or (span == 0.0 and rel == 0.0):
            return idx + 1
    return 1


def _build_antardashas(
    maha_lord: str,
    maha_years: float,
    theoretical_maha_start: datetime,
    birth_dt: datetime,
) -> List[Dict[str, Any]]:
    """Compute the 9 Antardashas (Bhuktis) inside a Mahadasha, clipped at birth_dt."""
    lord_names = [lord for lord, _ in VIMSHOTTARI_ORDER]
    start_idx = lord_names.index(maha_lord)
    ordered = VIMSHOTTARI_ORDER[start_idx:] + VIMSHOTTARI_ORDER[:start_idx]

    antardashas: List[Dict[str, Any]] = []
    cursor = theoretical_maha_start
    for antar_lord, antar_lord_years in ordered:
        duration_years = (maha_years * antar_lord_years) / VIMSHOTTARI_TOTAL_YEARS
        duration_days = duration_years * DAYS_PER_DASHA_YEAR
        antar_end = cursor + timedelta(days=duration_days)
        if antar_end > birth_dt:
            effective_start = max(cursor, birth_dt)
            antardashas.append(
                {
                    "lord": antar_lord,
                    "start_date": effective_start.date().isoformat(),
                    "end_date": antar_end.date().isoformat(),
                    "duration_years": round(
                        (antar_end - effective_start).total_seconds()
                        / (86400.0 * DAYS_PER_DASHA_YEAR),
                        4,
                    ),
                }
            )
        cursor = antar_end
    return antardashas


def calculate_vimshottari_dasha(
    moon_longitude: float,
    birth_dt_local: datetime,
    reference_dt: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Calculate Vimshottari Mahadasha and Antardasha periods from Moon's sidereal longitude."""
    nak = get_nakshatra_info(moon_longitude)
    deg_in_nak = float(nak["degree_in_nakshatra"])
    elapsed_fraction = deg_in_nak / NAKSHATRA_SPAN
    remaining_fraction = max(0.0, min(1.0, 1.0 - elapsed_fraction))

    lord_names = [lord for lord, _ in VIMSHOTTARI_ORDER]
    start_idx = lord_names.index(str(nak["lord"]))
    ordered_dashas = VIMSHOTTARI_ORDER[start_idx:] + VIMSHOTTARI_ORDER[:start_idx]

    first_lord, first_total_years = ordered_dashas[0]
    balance_years = first_total_years * remaining_fraction
    elapsed_years = first_total_years * elapsed_fraction

    # Theoretical start of the birth Mahadasha (before birth_dt_local)
    theoretical_first_start = birth_dt_local - timedelta(
        days=elapsed_years * DAYS_PER_DASHA_YEAR
    )

    mahadashas: List[Dict[str, Any]] = []
    cursor = theoretical_first_start

    for idx, (lord, total_years) in enumerate(ordered_dashas):
        maha_end = cursor + timedelta(days=total_years * DAYS_PER_DASHA_YEAR)
        effective_start = birth_dt_local if idx == 0 else cursor
        effective_years = balance_years if idx == 0 else float(total_years)

        antardashas = _build_antardashas(
            maha_lord=lord,
            maha_years=float(total_years),
            theoretical_maha_start=cursor,
            birth_dt=birth_dt_local,
        )
        mahadashas.append(
            {
                "lord": lord,
                "total_years": total_years,
                "effective_years": round(effective_years, 4),
                "start_date": effective_start.date().isoformat(),
                "end_date": maha_end.date().isoformat(),
                "is_birth_dasha": idx == 0,
                "antardashas": antardashas,
            }
        )
        cursor = maha_end

    # Identify active Mahadasha & Antardasha at reference_dt (defaults to current UTC date)
    ref_date_str = (
        reference_dt.astimezone(birth_dt_local.tzinfo).date().isoformat()
        if reference_dt is not None
        else datetime.now(birth_dt_local.tzinfo or timezone.utc).date().isoformat()
    )

    current_maha: Optional[Dict[str, Any]] = None
    current_antar: Optional[Dict[str, Any]] = None
    for maha in mahadashas:
        if maha["start_date"] <= ref_date_str <= maha["end_date"]:
            current_maha = {
                "lord": maha["lord"],
                "start_date": maha["start_date"],
                "end_date": maha["end_date"],
            }
            for antar in maha["antardashas"]:
                if antar["start_date"] <= ref_date_str <= antar["end_date"]:
                    current_antar = {
                        "lord": antar["lord"],
                        "start_date": antar["start_date"],
                        "end_date": antar["end_date"],
                    }
                    break
            break

    return {
        "system": "Vimshottari (120 Years)",
        "birth_nakshatra": nak["name"],
        "birth_nakshatra_lord": first_lord,
        "balance_at_birth": {
            "lord": first_lord,
            "years_decimal": round(balance_years, 4),
            **_years_to_ymd(balance_years),
        },
        "current_mahadasha": current_maha,
        "current_antardasha": current_antar,
        "mahadashas": mahadashas,
    }


def generate_kundli(
    birth_date: date,
    birth_time: time,
    latitude: float,
    longitude: float,
    timezone_name: Optional[str] = None,
    timezone_offset: Optional[float] = None,
    house_system: str = "whole_sign",
    use_true_node: bool = False,
    reference_datetime: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Generate complete Vedic Kundli: Lagna, 12 houses, 9 Grahas, and Vimshottari Dasha."""
    utc_dt, resolved_offset = to_utc_datetime(
        birth_date, birth_time, timezone_name, timezone_offset
    )
    local_tz = timezone(timedelta(hours=resolved_offset))
    birth_dt_local = datetime.combine(birth_date, birth_time, tzinfo=local_tz)

    jd_ut = datetime_to_jd(utc_dt)
    ayanamsa = get_ayanamsa(jd_ut)

    lagna_lon, cusps = calculate_houses_and_lagna(
        jd_ut=jd_ut,
        latitude=latitude,
        longitude=longitude,
        house_system=house_system,
    )
    lagna_rashi = get_rashi_info(lagna_lon)
    lagna_nakshatra = get_nakshatra_info(lagna_lon)

    planets = calculate_all_planets(jd_ut=jd_ut, use_true_node=use_true_node)

    house_planets: Dict[int, List[str]] = {i: [] for i in range(1, 13)}
    for planet in planets:
        h_num = _assign_house(
            planet_lon=float(planet["longitude"]),
            planet_rashi_id=int(planet["rashi"]["id"]),
            lagna_rashi_id=int(lagna_rashi["id"]),
            cusps=cusps,
            house_system=house_system,
        )
        planet["house"] = h_num
        house_planets[h_num].append(str(planet["name"]))

    houses: List[Dict[str, Any]] = []
    for idx in range(12):
        house_num = idx + 1
        if house_system == "whole_sign":
            rashi_idx = (int(lagna_rashi["id"]) - 1 + idx) % 12
            cusp_lon = float(rashi_idx * 30.0)
            rashi_meta = RASHIS[rashi_idx]
            house_rashi = {
                "id": rashi_meta["id"],
                "sanskrit": rashi_meta["sanskrit"],
                "english": rashi_meta["english"],
                "lord": rashi_meta["lord"],
            }
        else:
            cusp_lon = cusps[idx]
            rashi_info = get_rashi_info(cusp_lon)
            house_rashi = {
                "id": rashi_info["id"],
                "sanskrit": rashi_info["sanskrit"],
                "english": rashi_info["english"],
                "lord": rashi_info["lord"],
            }

        houses.append(
            {
                "house_number": house_num,
                "cusp_longitude": round(cusp_lon, 6),
                "cusp_dms": format_dms(cusp_lon),
                "rashi": house_rashi,
                "planets": house_planets[house_num],
            }
        )

    moon_planet = next(p for p in planets if p["name"] == "Moon")
    vimshottari = calculate_vimshottari_dasha(
        moon_longitude=float(moon_planet["longitude"]),
        birth_dt_local=birth_dt_local,
        reference_dt=reference_datetime,
    )

    return {
        "metadata": {
            "ayanamsa": "Lahiri (Chitra Paksha)",
            "ayanamsa_degrees": round(ayanamsa, 6),
            "ayanamsa_dms": format_dms(ayanamsa),
            "house_system": house_system,
            "node_type": "True" if use_true_node else "Mean",
            "julian_day_ut": round(jd_ut, 6),
            "local_datetime": birth_dt_local.isoformat(),
            "utc_datetime": utc_dt.isoformat(),
            "timezone_offset_hours": resolved_offset,
            "latitude": latitude,
            "longitude": longitude,
        },
        "lagna": {
            "longitude": round(lagna_lon, 6),
            "longitude_dms": format_dms(lagna_lon),
            "rashi": lagna_rashi,
            "nakshatra": lagna_nakshatra,
        },
        "houses": houses,
        "planets": planets,
        "vimshottari_dasha": vimshottari,
    }
