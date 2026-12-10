"""Swiss Ephemeris (pyswisseph) wrapper configured for Vedic Astrology (Lahiri Ayanamsa)."""

from __future__ import annotations

import threading
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import swisseph as swe

from app.core.constants import (
    GRAHA_SANSKRIT,
    NAKSHATRAS,
    NAKSHATRA_SPAN,
    PADA_SPAN,
    RASHIS,
)

# Thread lock because Swiss Ephemeris C library maintains global sidereal state.
_SWE_LOCK = threading.RLock()

# Configure Lahiri (Chitra Paksha) Ayanamsa at module load.
with _SWE_LOCK:
    swe.set_sid_mode(swe.SIDM_LAHIRI)

PLANET_BODIES: List[Tuple[str, int]] = [
    ("Sun", swe.SUN),
    ("Moon", swe.MOON),
    ("Mars", swe.MARS),
    ("Mercury", swe.MERCURY),
    ("Jupiter", swe.JUPITER),
    ("Venus", swe.VENUS),
    ("Saturn", swe.SATURN),
    ("Rahu", swe.MEAN_NODE),
]

HOUSE_SYSTEM_CODES: Dict[str, bytes] = {
    "whole_sign": b"W",
    "equal": b"E",
    "placidus": b"P",
    "sripati": b"O",
}


def normalize_angle(angle: float) -> float:
    """Normalize any degree angle to [0.0, 360.0)."""
    value = angle % 360.0
    if value < 0:
        value += 360.0
    if abs(value - 360.0) < 1e-12:
        value = 0.0
    return value


def format_dms(degrees: float) -> str:
    """Format a decimal degree value as DD°MM'SS\"."""
    deg_abs = abs(degrees)
    d = int(deg_abs)
    rem_min = (deg_abs - d) * 60.0
    m = int(rem_min)
    s = int(round((rem_min - m) * 60.0))
    if s == 60:
        s = 0
        m += 1
    if m == 60:
        m = 0
        d += 1
    sign = "-" if degrees < 0 else ""
    return f"{sign}{d:02d}°{m:02d}'{s:02d}\""


def get_rashi_info(sidereal_lon: float) -> Dict[str, Any]:
    """Return Rashi metadata and degree within sign for a sidereal longitude."""
    lon = normalize_angle(sidereal_lon)
    rashi_idx = int(lon // 30.0) % 12
    deg_in_sign = lon - (rashi_idx * 30.0)
    rashi = RASHIS[rashi_idx]
    return {
        "id": rashi["id"],
        "sanskrit": rashi["sanskrit"],
        "english": rashi["english"],
        "lord": rashi["lord"],
        "element": rashi["element"],
        "degree_in_rashi": round(deg_in_sign, 6),
        "degree_in_rashi_dms": format_dms(deg_in_sign),
    }


def get_nakshatra_info(sidereal_lon: float) -> Dict[str, Any]:
    """Return Nakshatra metadata and Pada (1-4) for a sidereal longitude."""
    lon = normalize_angle(sidereal_lon)
    nak_idx = int(lon // NAKSHATRA_SPAN) % 27
    deg_in_nak = lon - (nak_idx * NAKSHATRA_SPAN)
    pada = min(4, int(deg_in_nak // PADA_SPAN) + 1)
    nak = NAKSHATRAS[nak_idx]
    return {
        "id": nak["id"],
        "name": nak["name"],
        "lord": nak["lord"],
        "pada": pada,
        "gana": nak["gana"],
        "yoni": nak["yoni"],
        "nadi": nak["nadi"],
        "degree_in_nakshatra": round(deg_in_nak, 6),
    }


def to_utc_datetime(
    target_date: date,
    target_time: time,
    timezone_name: Optional[str] = None,
    timezone_offset: Optional[float] = None,
) -> Tuple[datetime, float]:
    """Convert local date/time + IANA timezone or hour offset to UTC datetime and numeric offset."""
    naive_dt = datetime.combine(target_date, target_time)
    if timezone_name:
        tz = ZoneInfo(timezone_name)
        aware_local = naive_dt.replace(tzinfo=tz)
        utc_dt = aware_local.astimezone(timezone.utc)
        offset_hours = aware_local.utcoffset().total_seconds() / 3600.0
        return utc_dt, offset_hours

    offset = 0.0 if timezone_offset is None else float(timezone_offset)
    tz = timezone(timedelta(hours=offset))
    aware_local = naive_dt.replace(tzinfo=tz)
    utc_dt = aware_local.astimezone(timezone.utc)
    return utc_dt, offset


def datetime_to_jd(utc_dt: datetime) -> float:
    """Convert a UTC datetime to Julian Day (UT)."""
    if utc_dt.tzinfo is not None:
        utc_dt = utc_dt.astimezone(timezone.utc)
    ut_hours = (
        utc_dt.hour
        + utc_dt.minute / 60.0
        + utc_dt.second / 3600.0
        + utc_dt.microsecond / 3_600_000_000.0
    )
    with _SWE_LOCK:
        return swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, ut_hours)


def jd_to_local_datetime(jd_ut: float, offset_hours: float) -> datetime:
    """Convert a Julian Day (UT) to a timezone-aware local datetime."""
    with _SWE_LOCK:
        year, month, day, ut_hour = swe.revjul(jd_ut)
    whole_hours = int(ut_hour)
    rem_minutes = (ut_hour - whole_hours) * 60.0
    whole_minutes = int(rem_minutes)
    rem_seconds = (rem_minutes - whole_minutes) * 60.0
    whole_seconds = int(round(rem_seconds))
    utc_dt = datetime(year, month, day, tzinfo=timezone.utc) + timedelta(
        hours=whole_hours, minutes=whole_minutes, seconds=whole_seconds
    )
    local_tz = timezone(timedelta(hours=offset_hours))
    return utc_dt.astimezone(local_tz)


def get_ayanamsa(jd_ut: float) -> float:
    """Return the Lahiri Ayanamsa in degrees for the given Julian Day (UT)."""
    with _SWE_LOCK:
        swe.set_sid_mode(swe.SIDM_LAHIRI)
        return float(swe.get_ayanamsa_ut(jd_ut))


def _calc_sidereal_body(jd_ut: float, body: int) -> Tuple[float, float]:
    """Calculate sidereal longitude and daily speed for a Swiss Ephemeris body."""
    with _SWE_LOCK:
        swe.set_sid_mode(swe.SIDM_LAHIRI)
        flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
        try:
            xx, _ = swe.calc_ut(jd_ut, body, flags)
        except swe.Error:
            # Fall back cleanly to built-in Moshier ephemeris when .se1 data files are absent.
            fallback_flags = swe.FLG_MOSEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
            xx, _ = swe.calc_ut(jd_ut, body, fallback_flags)
        return normalize_angle(float(xx[0])), float(xx[3])


def calculate_houses_and_lagna(
    jd_ut: float,
    latitude: float,
    longitude: float,
    house_system: str = "whole_sign",
) -> Tuple[float, List[float]]:
    """Calculate sidereal Ascendant (Lagna) and 12 house cusp longitudes."""
    hsys = HOUSE_SYSTEM_CODES.get(house_system, b"W")
    with _SWE_LOCK:
        swe.set_sid_mode(swe.SIDM_LAHIRI)
        cusps, ascmc = swe.houses_ex(jd_ut, latitude, longitude, hsys, swe.FLG_SIDEREAL)
    lagna_lon = normalize_angle(float(ascmc[0]))
    # pyswisseph returns 12 cusps (indices 0..11) in houses_ex
    cusp_list = [normalize_angle(float(c)) for c in cusps[:12]]
    return lagna_lon, cusp_list


def calculate_all_planets(
    jd_ut: float,
    use_true_node: bool = False,
) -> List[Dict[str, Any]]:
    """Calculate sidereal positions for all 9 Vedic Grahas (Sun through Ketu)."""
    planets: List[Dict[str, Any]] = []
    bodies = list(PLANET_BODIES)
    if use_true_node:
        bodies[-1] = ("Rahu", swe.TRUE_NODE)

    rahu_lon = 0.0
    rahu_speed = 0.0

    for name, body in bodies:
        lon, speed = _calc_sidereal_body(jd_ut, body)
        if name == "Rahu":
            rahu_lon = lon
            rahu_speed = speed
        rashi = get_rashi_info(lon)
        nakshatra = get_nakshatra_info(lon)
        planets.append(
            {
                "name": name,
                "sanskrit_name": GRAHA_SANSKRIT[name],
                "longitude": round(lon, 6),
                "longitude_dms": format_dms(lon),
                "speed": round(speed, 6),
                "is_retrograde": speed < 0.0,
                "rashi": rashi,
                "nakshatra": nakshatra,
            }
        )

    # Ketu is always exactly 180° opposite Rahu with identical speed.
    ketu_lon = normalize_angle(rahu_lon + 180.0)
    planets.append(
        {
            "name": "Ketu",
            "sanskrit_name": GRAHA_SANSKRIT["Ketu"],
            "longitude": round(ketu_lon, 6),
            "longitude_dms": format_dms(ketu_lon),
            "speed": round(rahu_speed, 6),
            "is_retrograde": rahu_speed < 0.0,
            "rashi": get_rashi_info(ketu_lon),
            "nakshatra": get_nakshatra_info(ketu_lon),
        }
    )
    return planets


def calculate_sun_moon_longitudes(jd_ut: float) -> Tuple[float, float]:
    """Return sidereal (Sun, Moon) longitudes in [0, 360) for a given Julian Day (UT)."""
    sun_lon, _ = _calc_sidereal_body(jd_ut, swe.SUN)
    moon_lon, _ = _calc_sidereal_body(jd_ut, swe.MOON)
    return sun_lon, moon_lon


def calculate_sunrise_sunset(
    local_date: date,
    latitude: float,
    longitude: float,
    offset_hours: float,
) -> Tuple[Optional[datetime], Optional[datetime]]:
    """Calculate local Sunrise and Sunset datetimes for a given local calendar date."""
    local_tz = timezone(timedelta(hours=offset_hours))
    local_midnight = datetime.combine(local_date, time(0, 0, 0), tzinfo=local_tz)
    jd_start = datetime_to_jd(local_midnight.astimezone(timezone.utc))
    geopos = (float(longitude), float(latitude), 0.0)

    sunrise_dt: Optional[datetime] = None
    sunset_dt: Optional[datetime] = None

    with _SWE_LOCK:
        try:
            res_rise = swe.rise_trans(
                jd_start,
                swe.SUN,
                rsmi=swe.CALC_RISE | swe.BIT_DISC_CENTER,
                geopos=geopos,
            )
            if res_rise and res_rise[0] >= 0:
                sunrise_dt = jd_to_local_datetime(float(res_rise[1][0]), offset_hours)
        except Exception:
            sunrise_dt = None

        try:
            jd_after_rise = (
                datetime_to_jd(sunrise_dt.astimezone(timezone.utc))
                if sunrise_dt is not None
                else jd_start
            )
            res_set = swe.rise_trans(
                jd_after_rise,
                swe.SUN,
                rsmi=swe.CALC_SET | swe.BIT_DISC_CENTER,
                geopos=geopos,
            )
            if res_set and res_set[0] >= 0:
                sunset_dt = jd_to_local_datetime(float(res_set[1][0]), offset_hours)
        except Exception:
            sunset_dt = None

    return sunrise_dt, sunset_dt
