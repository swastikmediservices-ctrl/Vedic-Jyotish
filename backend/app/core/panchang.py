"""Daily Vedic Panchang calculations: Tithi, Nakshatra, Yoga, Karana, Vara, Sunrise/Sunset."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Callable, Dict, Optional

from app.core.constants import (
    MOVABLE_KARANAS,
    NAKSHATRAS,
    NAKSHATRA_SPAN,
    TITHI_NAMES,
    VARA_NAMES,
    YOGA_NAMES,
)
from app.core.ephemeris import (
    calculate_sun_moon_longitudes,
    calculate_sunrise_sunset,
    datetime_to_jd,
    format_dms,
    get_ayanamsa,
    get_nakshatra_info,
    jd_to_local_datetime,
    normalize_angle,
    to_utc_datetime,
)


def _find_boundary_crossing(
    start_jd: float,
    target_step: float,
    value_fn: Callable[[float], float],
    max_search_days: float = 2.0,
) -> Optional[float]:
    """Find the next Julian Day (> start_jd) where value_fn(jd) crosses the next multiple of target_step."""
    v0 = normalize_angle(value_fn(start_jd))
    idx0 = int(v0 // target_step)
    next_boundary = ((idx0 + 1) * target_step) % 360.0

    # Step in 30-minute increments until boundary is bracketed
    step_days = 0.5 / 24.0
    prev_jd = start_jd
    prev_val = v0

    t = start_jd + step_days
    while t <= start_jd + max_search_days:
        cur_val = normalize_angle(value_fn(t))
        # Detect crossing of next_boundary in forward angular direction
        delta_prev = (next_boundary - prev_val) % 360.0
        step_motion = (cur_val - prev_val) % 360.0
        # Ignore tiny retrograde backward jitter (> 180° in positive mod)
        if step_motion < 180.0 and delta_prev <= step_motion:
            # Binary search within [prev_jd, t]
            lo, hi = prev_jd, t
            for _ in range(36):
                mid = 0.5 * (lo + hi)
                mid_val = normalize_angle(value_fn(mid))
                if (mid_val - prev_val) % 360.0 < delta_prev:
                    lo = mid
                else:
                    hi = mid
            return 0.5 * (lo + hi)
        prev_jd = t
        prev_val = cur_val
        t += step_days
    return None


def _tithi_angle(jd_ut: float) -> float:
    sun_lon, moon_lon = calculate_sun_moon_longitudes(jd_ut)
    return (moon_lon - sun_lon) % 360.0


def _moon_angle(jd_ut: float) -> float:
    _, moon_lon = calculate_sun_moon_longitudes(jd_ut)
    return moon_lon


def _yoga_angle(jd_ut: float) -> float:
    sun_lon, moon_lon = calculate_sun_moon_longitudes(jd_ut)
    return (sun_lon + moon_lon) % 360.0


def _get_karana_name(karana_index: int) -> Tuple[str, str]:
    """Return (karana_name, category) for 0-based index 0..59."""
    if karana_index == 0:
        return "Kimstughna", "Fixed (Sthira)"
    if 1 <= karana_index <= 56:
        return MOVABLE_KARANAS[(karana_index - 1) % 7], "Movable (Chara)"
    if karana_index == 57:
        return "Shakuni", "Fixed (Sthira)"
    if karana_index == 58:
        return "Chatushpada", "Fixed (Sthira)"
    return "Naga", "Fixed (Sthira)"


def generate_panchang(
    target_date: date,
    target_time: Optional[time],
    latitude: float,
    longitude: float,
    timezone_name: Optional[str] = None,
    timezone_offset: Optional[float] = None,
) -> Dict[str, Any]:
    """Compute daily Vedic Panchang (Vara, Tithi, Nakshatra, Yoga, Karana) with end times."""
    _, resolved_offset = to_utc_datetime(
        target_date, time(12, 0, 0), timezone_name, timezone_offset
    )
    sunrise_dt, sunset_dt = calculate_sunrise_sunset(
        local_date=target_date,
        latitude=latitude,
        longitude=longitude,
        offset_hours=resolved_offset,
    )

    # Traditional Panchang evaluates elements at Sunrise if no explicit time is supplied.
    if target_time is not None:
        utc_dt, resolved_offset = to_utc_datetime(
            target_date, target_time, timezone_name, timezone_offset
        )
        local_tz = timezone(timedelta(hours=resolved_offset))
        eval_local_dt = datetime.combine(target_date, target_time, tzinfo=local_tz)
    elif sunrise_dt is not None:
        eval_local_dt = sunrise_dt
        utc_dt = sunrise_dt.astimezone(timezone.utc)
    else:
        default_t = time(6, 0, 0)
        utc_dt, resolved_offset = to_utc_datetime(
            target_date, default_t, timezone_name, timezone_offset
        )
        local_tz = timezone(timedelta(hours=resolved_offset))
        eval_local_dt = datetime.combine(target_date, default_t, tzinfo=local_tz)

    jd_ut = datetime_to_jd(utc_dt)
    ayanamsa = get_ayanamsa(jd_ut)
    sun_lon, moon_lon = calculate_sun_moon_longitudes(jd_ut)

    # 1. Vara (weekday)
    vara = VARA_NAMES[target_date.weekday()]

    # 2. Tithi (12° each)
    tithi_diff = (moon_lon - sun_lon) % 360.0
    tithi_idx = int(tithi_diff // 12.0) % 30  # 0..29
    paksha = "Shukla Paksha" if tithi_idx < 15 else "Krishna Paksha"
    tithi_end_jd = _find_boundary_crossing(jd_ut, 12.0, _tithi_angle, max_search_days=2.0)
    tithi_end_dt = (
        jd_to_local_datetime(tithi_end_jd, resolved_offset).isoformat()
        if tithi_end_jd is not None
        else None
    )

    # 3. Nakshatra (13°20' each)
    nak_info = get_nakshatra_info(moon_lon)
    nak_end_jd = _find_boundary_crossing(
        jd_ut, NAKSHATRA_SPAN, _moon_angle, max_search_days=2.0
    )
    nak_end_dt = (
        jd_to_local_datetime(nak_end_jd, resolved_offset).isoformat()
        if nak_end_jd is not None
        else None
    )

    # 4. Yoga (13°20' each on Sun + Moon)
    yoga_sum = (sun_lon + moon_lon) % 360.0
    yoga_idx = int(yoga_sum // NAKSHATRA_SPAN) % 27
    yoga_end_jd = _find_boundary_crossing(
        jd_ut, NAKSHATRA_SPAN, _yoga_angle, max_search_days=2.0
    )
    yoga_end_dt = (
        jd_to_local_datetime(yoga_end_jd, resolved_offset).isoformat()
        if yoga_end_jd is not None
        else None
    )

    # 5. Karana (6° each on Moon - Sun)
    karana_idx = int(tithi_diff // 6.0) % 60
    karana_name, karana_type = _get_karana_name(karana_idx)
    karana_end_jd = _find_boundary_crossing(
        jd_ut, 6.0, _tithi_angle, max_search_days=1.5
    )
    karana_end_dt = (
        jd_to_local_datetime(karana_end_jd, resolved_offset).isoformat()
        if karana_end_jd is not None
        else None
    )

    return {
        "metadata": {
            "date": target_date.isoformat(),
            "evaluation_local_datetime": eval_local_dt.isoformat(),
            "evaluation_utc_datetime": utc_dt.isoformat(),
            "timezone_offset_hours": resolved_offset,
            "latitude": latitude,
            "longitude": longitude,
            "ayanamsa": "Lahiri (Chitra Paksha)",
            "ayanamsa_degrees": round(ayanamsa, 6),
            "ayanamsa_dms": format_dms(ayanamsa),
            "sunrise": sunrise_dt.isoformat() if sunrise_dt else None,
            "sunset": sunset_dt.isoformat() if sunset_dt else None,
        },
        "vara": vara,
        "tithi": {
            "number": tithi_idx + 1,
            "name": TITHI_NAMES[tithi_idx],
            "paksha": paksha,
            "progress_percent": round(((tithi_diff % 12.0) / 12.0) * 100.0, 2),
            "end_time": tithi_end_dt,
        },
        "nakshatra": {
            "number": nak_info["id"],
            "name": nak_info["name"],
            "lord": nak_info["lord"],
            "pada": nak_info["pada"],
            "progress_percent": round(
                (float(nak_info["degree_in_nakshatra"]) / NAKSHATRA_SPAN) * 100.0, 2
            ),
            "end_time": nak_end_dt,
        },
        "yoga": {
            "number": yoga_idx + 1,
            "name": YOGA_NAMES[yoga_idx],
            "progress_percent": round(
                ((yoga_sum % NAKSHATRA_SPAN) / NAKSHATRA_SPAN) * 100.0, 2
            ),
            "end_time": yoga_end_dt,
        },
        "karana": {
            "number": karana_idx + 1,
            "name": karana_name,
            "type": karana_type,
            "progress_percent": round(((tithi_diff % 6.0) / 6.0) * 100.0, 2),
            "end_time": karana_end_dt,
        },
    }
