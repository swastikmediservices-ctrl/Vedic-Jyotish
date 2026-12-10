"""Ashtakoota Gun Milan (36-point Vedic matchmaking) and Manglik (Kuja) Dosha calculations."""

from __future__ import annotations

from datetime import date, time
from typing import Any, Dict, List, Optional, Tuple

from app.core.constants import (
    NAKSHATRAS,
    PLANET_FRIENDSHIP,
    RASHI_VARNA,
    VASHYA_MATRIX,
    YONI_ENEMIES,
    YONI_GROUPS,
)
from app.core.ephemeris import (
    calculate_all_planets,
    calculate_houses_and_lagna,
    datetime_to_jd,
    get_nakshatra_info,
    get_rashi_info,
    to_utc_datetime,
)


def _get_vashya_category(rashi_id: int, deg_in_rashi: float) -> str:
    """Resolve Vashya category including half-sign splits for Sagittarius and Capricorn."""
    if rashi_id in (1, 2):  # Mesha, Vrishabha
        return "Chatushpada"
    if rashi_id in (3, 6, 7, 11):  # Mithuna, Kanya, Tula, Kumbha
        return "Manava"
    if rashi_id in (4, 12):  # Karka, Meena
        return "Jalachara"
    if rashi_id == 5:  # Simha
        return "Vanachara"
    if rashi_id == 8:  # Vrishchika
        return "Keeta"
    if rashi_id == 9:  # Dhanu: 0-15 Manava, 15-30 Chatushpada
        return "Manava" if deg_in_rashi < 15.0 else "Chatushpada"
    if rashi_id == 10:  # Makara: 0-15 Chatushpada, 15-30 Jalachara
        return "Chatushpada" if deg_in_rashi < 15.0 else "Jalachara"
    return "Manava"


def _score_varna(bride_rashi_id: int, groom_rashi_id: int) -> Dict[str, Any]:
    b_name, b_rank = RASHI_VARNA[bride_rashi_id]
    g_name, g_rank = RASHI_VARNA[groom_rashi_id]
    score = 1.0 if g_rank >= b_rank else 0.0
    return {
        "koota": "Varna",
        "max_points": 1.0,
        "points": score,
        "bride_value": b_name,
        "groom_value": g_name,
        "description": "Spiritual and ego compatibility based on Rashi Varna.",
    }


def _score_vashya(
    bride_rashi_id: int,
    bride_deg: float,
    groom_rashi_id: int,
    groom_deg: float,
) -> Dict[str, Any]:
    b_cat = _get_vashya_category(bride_rashi_id, bride_deg)
    g_cat = _get_vashya_category(groom_rashi_id, groom_deg)
    score = VASHYA_MATRIX.get((b_cat, g_cat), 1.0)
    return {
        "koota": "Vashya",
        "max_points": 2.0,
        "points": score,
        "bride_value": b_cat,
        "groom_value": g_cat,
        "description": "Mutual attraction and influence between Moon signs.",
    }


def _score_tara(bride_nak_id: int, groom_nak_id: int) -> Dict[str, Any]:
    # Count from Bride to Groom and Groom to Bride (1-based inclusive)
    dist_b_to_g = ((groom_nak_id - bride_nak_id) % 27) + 1
    dist_g_to_b = ((bride_nak_id - groom_nak_id) % 27) + 1

    tara_b_to_g = ((dist_b_to_g - 1) % 9) + 1
    tara_g_to_b = ((dist_g_to_b - 1) % 9) + 1

    # Taras 3 (Vipat), 5 (Pratyak), 7 (Naidhana) are inauspicious
    inauspicious = {3, 5, 7}
    b_ok = tara_b_to_g not in inauspicious
    g_ok = tara_g_to_b not in inauspicious

    if b_ok and g_ok:
        score = 3.0
    elif b_ok or g_ok:
        score = 1.5
    else:
        score = 0.0

    return {
        "koota": "Tara",
        "max_points": 3.0,
        "points": score,
        "bride_value": f"Tara {tara_g_to_b} (from Groom)",
        "groom_value": f"Tara {tara_b_to_g} (from Bride)",
        "description": "Destiny, health, and longevity compatibility across Nakshatras.",
    }


def _score_yoni(bride_nak_id: int, groom_nak_id: int) -> Dict[str, Any]:
    b_yoni = str(NAKSHATRAS[bride_nak_id - 1]["yoni"])
    g_yoni = str(NAKSHATRAS[groom_nak_id - 1]["yoni"])

    if b_yoni == g_yoni:
        score = 4.0
    elif YONI_ENEMIES.get(b_yoni) == g_yoni:
        score = 0.0
    elif g_yoni in YONI_GROUPS.get(b_yoni, []):
        score = 3.0
    else:
        # Check mild friction pairs vs neutral
        b_enemy = YONI_ENEMIES.get(b_yoni)
        g_enemy = YONI_ENEMIES.get(g_yoni)
        if b_enemy and g_enemy and b_enemy in YONI_GROUPS.get(g_yoni, []):
            score = 1.0
        else:
            score = 2.0

    return {
        "koota": "Yoni",
        "max_points": 4.0,
        "points": score,
        "bride_value": b_yoni,
        "groom_value": g_yoni,
        "description": "Physical, instinctual, and biological compatibility.",
    }


def _score_graha_maitri(bride_lord: str, groom_lord: str) -> Dict[str, Any]:
    if bride_lord == groom_lord:
        score = 5.0
    else:
        rel_b_to_g = PLANET_FRIENDSHIP[bride_lord][groom_lord]
        rel_g_to_b = PLANET_FRIENDSHIP[groom_lord][bride_lord]
        pair = {rel_b_to_g, rel_g_to_b}
        if pair == {"Friend"}:
            score = 5.0
        elif pair == {"Friend", "Neutral"}:
            score = 4.0
        elif pair == {"Neutral"}:
            score = 3.0
        elif pair == {"Friend", "Enemy"}:
            score = 1.0
        elif pair == {"Neutral", "Enemy"}:
            score = 0.5
        else:  # {"Enemy"}
            score = 0.0

    return {
        "koota": "Graha Maitri",
        "max_points": 5.0,
        "points": score,
        "bride_value": bride_lord,
        "groom_value": groom_lord,
        "description": "Mental harmony and friendship between Moon sign lords.",
    }


def _score_gana(bride_nak_id: int, groom_nak_id: int) -> Dict[str, Any]:
    b_gana = str(NAKSHATRAS[bride_nak_id - 1]["gana"])
    g_gana = str(NAKSHATRAS[groom_nak_id - 1]["gana"])

    # Standard classical Ashtakoota Gana scoring matrix (Bride, Groom)
    gana_table: Dict[Tuple[str, str], float] = {
        ("Deva", "Deva"): 6.0,
        ("Deva", "Manushya"): 5.0,
        ("Deva", "Rakshasa"): 1.0,
        ("Manushya", "Deva"): 6.0,
        ("Manushya", "Manushya"): 6.0,
        ("Manushya", "Rakshasa"): 0.0,
        ("Rakshasa", "Deva"): 0.0,
        ("Rakshasa", "Manushya"): 0.0,
        ("Rakshasa", "Rakshasa"): 6.0,
    }
    score = gana_table[(b_gana, g_gana)]
    return {
        "koota": "Gana",
        "max_points": 6.0,
        "points": score,
        "bride_value": b_gana,
        "groom_value": g_gana,
        "description": "Temperament and lifestyle compatibility (Deva, Manushya, Rakshasa).",
    }


def _score_bhakoot(
    bride_rashi_id: int,
    groom_rashi_id: int,
    bride_lord: str,
    groom_lord: str,
) -> Tuple[Dict[str, Any], Optional[str]]:
    # Distance from Bride to Groom (1..12)
    dist = ((groom_rashi_id - bride_rashi_id) % 12) + 1
    # Inauspicious pairs: 2/12 (2 or 12), 5/9 (5 or 9), 6/8 (6 or 8)
    dosha_distances = {2, 12, 5, 9, 6, 8}
    dosha_note: Optional[str] = None

    if dist not in dosha_distances:
        score = 7.0
    else:
        score = 0.0
        pair_label = {
            2: "2/12 (Dwirdwadasha)",
            12: "2/12 (Dwirdwadasha)",
            5: "5/9 (Navapanchama)",
            9: "5/9 (Navapanchama)",
            6: "6/8 (Shadashtaka)",
            8: "6/8 (Shadashtaka)",
        }[dist]
        if bride_lord == groom_lord or (
            PLANET_FRIENDSHIP[bride_lord][groom_lord] == "Friend"
            and PLANET_FRIENDSHIP[groom_lord][bride_lord] == "Friend"
        ):
            dosha_note = f"Bhakoot {pair_label} present, mitigated by friendly/same Rashi lord."
        else:
            dosha_note = f"Bhakoot Dosha: {pair_label}."

    return (
        {
            "koota": "Bhakoot",
            "max_points": 7.0,
            "points": score,
            "bride_value": f"Rashi #{bride_rashi_id}",
            "groom_value": f"Rashi #{groom_rashi_id}",
            "description": "Emotional, family, and financial prosperity alignment.",
        },
        dosha_note,
    )


def _score_nadi(
    bride_nak_id: int,
    groom_nak_id: int,
    bride_rashi_id: int,
    groom_rashi_id: int,
) -> Tuple[Dict[str, Any], Optional[str]]:
    b_nadi = str(NAKSHATRAS[bride_nak_id - 1]["nadi"])
    g_nadi = str(NAKSHATRAS[groom_nak_id - 1]["nadi"])

    dosha_note: Optional[str] = None
    if b_nadi != g_nadi:
        score = 8.0
    else:
        score = 0.0
        if bride_rashi_id == groom_rashi_id and bride_nak_id != groom_nak_id:
            dosha_note = f"Nadi Dosha ({b_nadi}), partially mitigated (same Rashi, different Nakshatra)."
        else:
            dosha_note = f"Nadi Dosha: Both charts have {b_nadi} Nadi."

    return (
        {
            "koota": "Nadi",
            "max_points": 8.0,
            "points": score,
            "bride_value": b_nadi,
            "groom_value": g_nadi,
            "description": "Genetic, health, and progeny compatibility (Adi, Madhya, Antya).",
        },
        dosha_note,
    )


def _extract_chart_summary(
    birth_date: date,
    birth_time: time,
    latitude: float,
    longitude: float,
    timezone_name: Optional[str],
    timezone_offset: Optional[float],
) -> Dict[str, Any]:
    utc_dt, resolved_offset = to_utc_datetime(
        birth_date, birth_time, timezone_name, timezone_offset
    )
    jd_ut = datetime_to_jd(utc_dt)
    lagna_lon, _ = calculate_houses_and_lagna(jd_ut, latitude, longitude, "whole_sign")
    lagna_rashi = get_rashi_info(lagna_lon)
    planets = calculate_all_planets(jd_ut)

    moon = next(p for p in planets if p["name"] == "Moon")
    mars = next(p for p in planets if p["name"] == "Mars")

    mars_house = ((int(mars["rashi"]["id"]) - int(lagna_rashi["id"])) % 12) + 1
    is_manglik = mars_house in {1, 2, 4, 7, 8, 12}

    return {
        "utc_datetime": utc_dt.isoformat(),
        "timezone_offset_hours": resolved_offset,
        "lagna_rashi": lagna_rashi,
        "moon_longitude": moon["longitude"],
        "moon_rashi": moon["rashi"],
        "moon_nakshatra": moon["nakshatra"],
        "mars_house_from_lagna": mars_house,
        "is_manglik": is_manglik,
    }


def evaluate_matchmaking(
    bride: Dict[str, Any],
    groom: Dict[str, Any],
) -> Dict[str, Any]:
    """Compute Ashtakoota Gun Milan (out of 36) and Manglik check between Bride and Groom."""
    b_chart = _extract_chart_summary(**bride)
    g_chart = _extract_chart_summary(**groom)

    b_rashi_id = int(b_chart["moon_rashi"]["id"])
    g_rashi_id = int(g_chart["moon_rashi"]["id"])
    b_deg = float(b_chart["moon_rashi"]["degree_in_rashi"])
    g_deg = float(g_chart["moon_rashi"]["degree_in_rashi"])
    b_lord = str(b_chart["moon_rashi"]["lord"])
    g_lord = str(g_chart["moon_rashi"]["lord"])
    b_nak_id = int(b_chart["moon_nakshatra"]["id"])
    g_nak_id = int(g_chart["moon_nakshatra"]["id"])

    varna = _score_varna(b_rashi_id, g_rashi_id)
    vashya = _score_vashya(b_rashi_id, b_deg, g_rashi_id, g_deg)
    tara = _score_tara(b_nak_id, g_nak_id)
    yoni = _score_yoni(b_nak_id, g_nak_id)
    graha_maitri = _score_graha_maitri(b_lord, g_lord)
    gana = _score_gana(b_nak_id, g_nak_id)
    bhakoot, bhakoot_note = _score_bhakoot(b_rashi_id, g_rashi_id, b_lord, g_lord)
    nadi, nadi_note = _score_nadi(b_nak_id, g_nak_id, b_rashi_id, g_rashi_id)

    kootas: List[Dict[str, Any]] = [
        varna,
        vashya,
        tara,
        yoni,
        graha_maitri,
        gana,
        bhakoot,
        nadi,
    ]
    total_points = round(sum(float(k["points"]) for k in kootas), 2)
    max_points = 36.0
    percentage = round((total_points / max_points) * 100.0, 2)

    if total_points >= 32.0:
        verdict = "Excellent Match"
    elif total_points >= 25.0:
        verdict = "Very Good Match"
    elif total_points >= 18.0:
        verdict = "Acceptable / Average Match"
    else:
        verdict = "Not Recommended (Low Score)"

    doshas: List[str] = []
    if bhakoot_note:
        doshas.append(bhakoot_note)
    if nadi_note:
        doshas.append(nadi_note)
    if b_chart["is_manglik"] != g_chart["is_manglik"]:
        doshas.append(
            "Manglik mismatch: One partner has Mars in houses 1, 2, 4, 7, 8, or 12."
        )

    return {
        "total_points": total_points,
        "max_points": max_points,
        "percentage": percentage,
        "is_recommended": total_points >= 18.0,
        "verdict": verdict,
        "kootas": kootas,
        "doshas": doshas,
        "manglik_analysis": {
            "bride_is_manglik": b_chart["is_manglik"],
            "bride_mars_house": b_chart["mars_house_from_lagna"],
            "groom_is_manglik": g_chart["is_manglik"],
            "groom_mars_house": g_chart["mars_house_from_lagna"],
            "compatible": b_chart["is_manglik"] == g_chart["is_manglik"],
        },
        "bride_summary": b_chart,
        "groom_summary": g_chart,
    }
