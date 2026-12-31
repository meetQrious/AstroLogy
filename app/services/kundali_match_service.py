import asyncio
import json
import logging
from typing import Dict, List, Literal, Optional, Tuple
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.kundali_match import KundaliMatch
from app.schemas.birth_profile import BirthProfileCreate
from app.schemas.kundali import KundaliChartData, PlanetPosition
from app.schemas.match import (
    DoshaCheck,
    GunaItem,
    KundaliMatchCreate,
    KundaliMatchListItem,
    KundaliMatchReport,
    KundaliMatchResponse,
    ManglikComparison,
    ManglikPersonDetail,
    MatchAnalysis,
    MatchPersonInput,
    MatchPersonSnapshot,
)
from app.services import (
    birth_profile_service,
    kundali_service,
    place_service,
    rectification_service,
    vedic_analysis,
)
from app.services.horoscope_service import _SWE_LOCK

logger = logging.getLogger(__name__)

# ── Classical Ashtakoota (36-Point Guna Milan) Lookup Tables ────────────────

_VARNA_BY_RASHI: Dict[int, Tuple[str, int]] = {
    3: ("Brahmin", 4),
    7: ("Brahmin", 4),
    11: ("Brahmin", 4),
    0: ("Kshatriya", 3),
    4: ("Kshatriya", 3),
    8: ("Kshatriya", 3),
    1: ("Vaishya", 2),
    5: ("Vaishya", 2),
    9: ("Vaishya", 2),
    2: ("Shudra", 1),
    6: ("Shudra", 1),
    10: ("Shudra", 1),
}

_VASHYA_MATRIX: Dict[Tuple[str, str], float] = {
    ("Chatushpada", "Chatushpada"): 2.0,
    ("Chatushpada", "Manava"): 0.5,
    ("Chatushpada", "Jalachara"): 1.0,
    ("Chatushpada", "Vanachara"): 0.5,
    ("Chatushpada", "Keeta"): 1.0,
    ("Manava", "Chatushpada"): 0.5,
    ("Manava", "Manava"): 2.0,
    ("Manava", "Jalachara"): 1.0,
    ("Manava", "Vanachara"): 0.0,
    ("Manava", "Keeta"): 1.0,
    ("Jalachara", "Chatushpada"): 1.0,
    ("Jalachara", "Manava"): 1.0,
    ("Jalachara", "Jalachara"): 2.0,
    ("Jalachara", "Vanachara"): 0.5,
    ("Jalachara", "Keeta"): 1.0,
    ("Vanachara", "Chatushpada"): 0.5,
    ("Vanachara", "Manava"): 0.0,
    ("Vanachara", "Jalachara"): 0.5,
    ("Vanachara", "Vanachara"): 2.0,
    ("Vanachara", "Keeta"): 0.0,
    ("Keeta", "Chatushpada"): 1.0,
    ("Keeta", "Manava"): 1.0,
    ("Keeta", "Jalachara"): 1.0,
    ("Keeta", "Vanachara"): 0.0,
    ("Keeta", "Keeta"): 2.0,
}

# Indexed by Nakshatra 0..26 (Ashwini .. Revati)
_YONI_BY_NAK: List[str] = [
    "Horse",     # 0 Ashwini
    "Elephant",  # 1 Bharani
    "Sheep",     # 2 Krittika
    "Serpent",   # 3 Rohini
    "Serpent",   # 4 Mrigashira
    "Dog",       # 5 Ardra
    "Cat",       # 6 Punarvasu
    "Sheep",     # 7 Pushya
    "Cat",       # 8 Ashlesha
    "Rat",       # 9 Magha
    "Rat",       # 10 Purva Phalguni
    "Cow",       # 11 Uttara Phalguni
    "Buffalo",   # 12 Hasta
    "Tiger",     # 13 Chitra
    "Buffalo",   # 14 Swati
    "Tiger",     # 15 Vishakha
    "Deer",      # 16 Anuradha
    "Deer",      # 17 Jyeshtha
    "Dog",       # 18 Mula
    "Monkey",    # 19 Purva Ashadha
    "Mongoose",  # 20 Uttara Ashadha
    "Monkey",    # 21 Shravana
    "Lion",      # 22 Dhanishta
    "Horse",     # 23 Shatabhisha
    "Lion",      # 24 Purva Bhadrapada
    "Cow",       # 25 Uttara Bhadrapada
    "Elephant",  # 26 Revati
]

_YONI_ORDER: List[str] = [
    "Horse", "Elephant", "Sheep", "Serpent", "Dog", "Cat", "Rat",
    "Cow", "Buffalo", "Tiger", "Deer", "Monkey", "Mongoose", "Lion",
]

# Standard 14x14 Yoni Maitri table (symmetric)
_YONI_SCORES: List[List[int]] = [
    # Ho El Sh Se Do Ca Ra Co Bu Ti De Mo Mg Li
    [4, 2, 2, 3, 2, 2, 2, 1, 0, 1, 3, 3, 2, 1],  # Horse
    [2, 4, 3, 3, 2, 2, 2, 2, 3, 1, 2, 3, 2, 0],  # Elephant
    [2, 3, 4, 2, 1, 2, 1, 3, 3, 1, 2, 0, 3, 1],  # Sheep
    [3, 3, 2, 4, 2, 1, 1, 1, 1, 2, 2, 2, 0, 2],  # Serpent
    [2, 2, 1, 2, 4, 2, 1, 2, 2, 1, 0, 2, 1, 1],  # Dog
    [2, 2, 2, 1, 2, 4, 0, 2, 2, 1, 3, 3, 2, 1],  # Cat
    [2, 2, 1, 1, 1, 0, 4, 2, 2, 2, 2, 2, 1, 2],  # Rat
    [1, 2, 3, 1, 2, 2, 2, 4, 3, 0, 3, 2, 2, 1],  # Cow
    [0, 3, 3, 1, 2, 2, 2, 3, 4, 1, 2, 2, 2, 1],  # Buffalo
    [1, 1, 1, 2, 1, 1, 2, 0, 1, 4, 1, 1, 2, 1],  # Tiger
    [3, 2, 2, 2, 0, 3, 2, 3, 2, 1, 4, 2, 2, 1],  # Deer
    [3, 3, 0, 2, 2, 3, 2, 2, 2, 1, 2, 4, 3, 2],  # Monkey
    [2, 2, 3, 0, 1, 2, 1, 2, 2, 2, 2, 3, 4, 2],  # Mongoose
    [1, 0, 1, 2, 1, 1, 2, 1, 1, 1, 1, 2, 2, 4],  # Lion
]

# Natural planetary friendships (Naisargika Maitri)
_NATURAL_FRIENDS: Dict[str, Tuple[set[str], set[str]]] = {
    "Sun": ({"Moon", "Mars", "Jupiter"}, {"Venus", "Saturn"}),
    "Moon": ({"Sun", "Mercury"}, set()),
    "Mars": ({"Sun", "Moon", "Jupiter"}, {"Mercury"}),
    "Mercury": ({"Sun", "Venus"}, {"Moon"}),
    "Jupiter": ({"Sun", "Moon", "Mars"}, {"Mercury", "Venus"}),
    "Venus": ({"Mercury", "Saturn"}, {"Sun", "Moon"}),
    "Saturn": ({"Mercury", "Venus"}, {"Sun", "Moon", "Mars"}),
}

_GANA_DEVA = {0, 4, 6, 7, 12, 14, 16, 21, 26}
_GANA_MANUSHYA = {1, 3, 5, 10, 11, 19, 20, 24, 25}
_GANA_RAKSHASA = {2, 8, 9, 13, 15, 17, 18, 22, 23}

# (boy_gana, girl_gana) -> points
_GANA_SCORES: Dict[Tuple[str, str], float] = {
    ("Deva", "Deva"): 6.0,
    ("Manushya", "Manushya"): 6.0,
    ("Rakshasa", "Rakshasa"): 6.0,
    ("Deva", "Manushya"): 6.0,
    ("Manushya", "Deva"): 5.0,
    ("Deva", "Rakshasa"): 1.0,
    ("Rakshasa", "Deva"): 0.0,
    ("Manushya", "Rakshasa"): 0.0,
    ("Rakshasa", "Manushya"): 0.0,
}

_NADI_ADI = {0, 5, 6, 11, 12, 17, 18, 23, 24}
_NADI_MADHYA = {1, 4, 7, 10, 13, 16, 19, 22, 25}
_NADI_ANTYA = {2, 3, 8, 9, 14, 15, 20, 21, 26}


class _GeminiMatchAnalysisPayload(BaseModel):
    headline: str
    verdict_summary: str
    relationship_strengths: List[str] = Field(min_length=2, max_length=5)
    potential_challenges: List[str] = Field(min_length=1, max_length=5)
    emotional_compatibility: str
    communication_and_values: str
    family_and_longevity: str
    dasha_harmony: str
    remedies_and_guidance: List[str] = Field(min_length=2, max_length=5)


def _nak_index(moon: PlanetPosition) -> int:
    return kundali_service.NAKSHATRAS.index(moon.nakshatra)


def _get_vashya(moon: PlanetPosition) -> str:
    r = moon.rashi_index
    deg = moon.degree_in_sign
    if r in (0, 1):
        return "Chatushpada"
    if r in (2, 5, 6, 10):
        return "Manava"
    if r in (3, 11):
        return "Jalachara"
    if r == 4:
        return "Vanachara"
    if r == 7:
        return "Keeta"
    if r == 8:
        return "Manava" if deg < 15.0 else "Chatushpada"
    # r == 9 (Capricorn)
    return "Chatushpada" if deg < 15.0 else "Jalachara"


def _relation(lord_a: str, lord_b: str) -> str:
    if lord_a == lord_b:
        return "friend"
    friends, enemies = _NATURAL_FRIENDS[lord_a]
    if lord_b in friends:
        return "friend"
    if lord_b in enemies:
        return "enemy"
    return "neutral"


def _get_gana(nak_idx: int) -> str:
    if nak_idx in _GANA_DEVA:
        return "Deva"
    if nak_idx in _GANA_MANUSHYA:
        return "Manushya"
    return "Rakshasa"


def _get_nadi(nak_idx: int) -> str:
    if nak_idx in _NADI_ADI:
        return "Adi"
    if nak_idx in _NADI_MADHYA:
        return "Madhya"
    return "Antya"


def _status_for_score(
    obtained: float,
    max_pts: float,
    dosha_cancelled: bool = False,
) -> Literal["favorable", "moderate", "challenging"]:
    if dosha_cancelled:
        return "moderate"
    ratio = obtained / max_pts if max_pts > 0 else 0.0
    if ratio >= 0.7:
        return "favorable"
    if ratio >= 0.4:
        return "moderate"
    return "challenging"


def _compute_gunas(
    boy_chart: KundaliChartData,
    girl_chart: KundaliChartData,
) -> Tuple[List[GunaItem], List[DoshaCheck]]:
    boy_moon = next(p for p in boy_chart.planets if p.name == "Moon")
    girl_moon = next(p for p in girl_chart.planets if p.name == "Moon")
    b_nak = _nak_index(boy_moon)
    g_nak = _nak_index(girl_moon)
    b_rashi = boy_moon.rashi_index
    g_rashi = girl_moon.rashi_index
    b_lord = vedic_analysis.RASHI_LORDS[b_rashi]
    g_lord = vedic_analysis.RASHI_LORDS[g_rashi]

    gunas: List[GunaItem] = []
    doshas: List[DoshaCheck] = []

    # 1. Varna (1 pt)
    b_varna, b_rank = _VARNA_BY_RASHI[b_rashi]
    g_varna, g_rank = _VARNA_BY_RASHI[g_rashi]
    varna_pts = 1.0 if b_rank >= g_rank else 0.0
    gunas.append(
        GunaItem(
            key="varna",
            name="Varna",
            sanskrit_name="वर्ण",
            max_points=1.0,
            obtained_points=varna_pts,
            boy_value=b_varna,
            girl_value=g_varna,
            status=_status_for_score(varna_pts, 1.0),
            description="Spiritual mindset, personal ego balance, and shared duty orientation.",
            impact=(
                "Natural alignment in approach to responsibilities and life outlook."
                if varna_pts == 1.0
                else "Slightly different pace in personal drive; mutual respect keeps harmony."
            ),
        )
    )

    # 2. Vashya (2 pts)
    b_vashya = _get_vashya(boy_moon)
    g_vashya = _get_vashya(girl_moon)
    vashya_pts = _VASHYA_MATRIX[(b_vashya, g_vashya)]
    gunas.append(
        GunaItem(
            key="vashya",
            name="Vashya",
            sanskrit_name="वश्य",
            max_points=2.0,
            obtained_points=vashya_pts,
            boy_value=b_vashya,
            girl_value=g_vashya,
            status=_status_for_score(vashya_pts, 2.0),
            description="Mutual attraction, adaptability, and natural emotional influence.",
            impact=(
                "Strong natural pull and ease in understanding each other's preferences."
                if vashya_pts >= 1.5
                else "Moderate balance of influence; compromise supports shared decisions."
                if vashya_pts >= 1.0
                else "Distinct temperaments; patience helps avoid power struggles."
            ),
        )
    )

    # 3. Tara / Dina (3 pts)
    tara_names = {
        1: "Janma",
        2: "Sampat",
        3: "Vipat",
        4: "Kshema",
        5: "Pratyak",
        6: "Sadhaka",
        7: "Naidhana",
        8: "Mitra",
        9: "Parama Mitra",
    }
    b_to_g = (((b_nak - g_nak) % 27) + 1) % 9 or 9
    g_to_b = (((g_nak - b_nak) % 27) + 1) % 9 or 9
    bad_taras = {3, 5, 7}
    b_good = b_to_g not in bad_taras
    g_good = g_to_b not in bad_taras
    tara_pts = 3.0 if (b_good and g_good) else (1.5 if (b_good or g_good) else 0.0)
    gunas.append(
        GunaItem(
            key="tara",
            name="Tara (Dina)",
            sanskrit_name="तारा",
            max_points=3.0,
            obtained_points=tara_pts,
            boy_value=f"{tara_names[b_to_g]} ({'Auspicious' if b_good else 'Challenging'})",
            girl_value=f"{tara_names[g_to_b]} ({'Auspicious' if g_good else 'Challenging'})",
            status=_status_for_score(tara_pts, 3.0),
            description="Day-to-day fortune, wellbeing, and smoothness of life together.",
            impact=(
                "Supportive mutual luck and steady wellbeing across life phases."
                if tara_pts == 3.0
                else "Mixed star balance — one partner uplifts the other's rhythm."
                if tara_pts == 1.5
                else "Friction in timing/energy at times; mindful communication helps."
            ),
        )
    )

    # 4. Yoni (4 pts)
    b_yoni = _YONI_BY_NAK[b_nak]
    g_yoni = _YONI_BY_NAK[g_nak]
    yoni_pts = float(_YONI_SCORES[_YONI_ORDER.index(b_yoni)][_YONI_ORDER.index(g_yoni)])
    gunas.append(
        GunaItem(
            key="yoni",
            name="Yoni",
            sanskrit_name="योनि",
            max_points=4.0,
            obtained_points=yoni_pts,
            boy_value=b_yoni,
            girl_value=g_yoni,
            status=_status_for_score(yoni_pts, 4.0),
            description="Intimacy, physical affinity, instincts, and day-to-day comfort.",
            impact=(
                "Warm affection and strong physical/instinctive rapport."
                if yoni_pts >= 3.0
                else "Workable comfort that grows deeper with trust and openness."
                if yoni_pts >= 2.0
                else "Different instinctive styles; empathy and patience build closeness."
            ),
        )
    )

    # 5. Graha Maitri (5 pts)
    rel_bg = _relation(b_lord, g_lord)
    rel_gb = _relation(g_lord, b_lord)
    pair_rel = frozenset({rel_bg, rel_gb})
    if b_lord == g_lord or pair_rel == {"friend"}:
        maitri_pts = 5.0
    elif pair_rel == {"friend", "neutral"}:
        maitri_pts = 4.0
    elif pair_rel == {"neutral"}:
        maitri_pts = 3.0
    elif pair_rel == {"friend", "enemy"}:
        maitri_pts = 1.0
    elif pair_rel == {"neutral", "enemy"}:
        maitri_pts = 0.5
    else:
        maitri_pts = 0.0
    gunas.append(
        GunaItem(
            key="maitri",
            name="Graha Maitri",
            sanskrit_name="ग्रह मैत्री",
            max_points=5.0,
            obtained_points=maitri_pts,
            boy_value=b_lord,
            girl_value=g_lord,
            status=_status_for_score(maitri_pts, 5.0),
            description="Mental friendship, communication ease, and shared values.",
            impact=(
                "Strong intellectual rapport and natural friendship at the core of marriage."
                if maitri_pts >= 4.0
                else "Balanced understanding where shared goals bridge minor differences."
                if maitri_pts >= 3.0
                else "Differing mental styles; active listening prevents misunderstandings."
            ),
        )
    )

    # 6. Gana (6 pts)
    b_gana = _get_gana(b_nak)
    g_gana = _get_gana(g_nak)
    gana_pts = _GANA_SCORES[(b_gana, g_gana)]
    gana_dosha = gana_pts <= 1.0
    gana_cancelled = gana_dosha and (b_lord == g_lord or maitri_pts >= 4.0)
    gana_cancel_reason = (
        "Cancelled due to strong Graha Maitri (friendly/same Moon sign lords)."
        if gana_cancelled
        else None
    )
    gunas.append(
        GunaItem(
            key="gana",
            name="Gana",
            sanskrit_name="गण",
            max_points=6.0,
            obtained_points=gana_pts,
            boy_value=b_gana,
            girl_value=g_gana,
            status=_status_for_score(gana_pts, 6.0, dosha_cancelled=gana_cancelled),
            description="Core temperament, emotional reactions, and lifestyle rhythm.",
            impact=(
                "Very harmonious temperament and reactions to everyday life."
                if gana_pts >= 5.0
                else (
                    "Different temperaments softened by strong mental friendship."
                    if gana_cancelled
                    else "Contrasting temperaments; calm conflict resolution is important."
                )
            ),
            has_dosha=gana_dosha,
            dosha_cancelled=gana_cancelled,
            cancellation_reason=gana_cancel_reason,
        )
    )
    if gana_dosha:
        doshas.append(
            DoshaCheck(
                name="Gana Dosha",
                present=True,
                cancelled=gana_cancelled,
                severity="low" if gana_cancelled else "moderate",
                detail=(
                    f"{b_gana} (Boy) and {g_gana} (Girl) temperaments can react differently "
                    "during stress or disagreements."
                ),
                cancellation_reason=gana_cancel_reason,
            )
        )

    # 7. Bhakoot (7 pts)
    dist = ((g_rashi - b_rashi) % 12) + 1
    inv_dist = ((b_rashi - g_rashi) % 12) + 1
    bhakoot_pair = tuple(sorted((dist, inv_dist)))
    bad_bhakoot_labels = {
        (2, 12): "Dwirdwadash (2/12)",
        (5, 9): "Navpancham (5/9)",
        (6, 8): "Shadashtak (6/8)",
    }
    bhakoot_dosha_name = bad_bhakoot_labels.get(bhakoot_pair)
    bhakoot_has_dosha = bhakoot_dosha_name is not None
    bhakoot_pts = 0.0 if bhakoot_has_dosha else 7.0
    bhakoot_cancelled = False
    bhakoot_cancel_reason: Optional[str] = None
    if bhakoot_has_dosha:
        if b_lord == g_lord:
            bhakoot_cancelled = True
            bhakoot_cancel_reason = (
                f"Cancelled because both Moon signs are ruled by the same lord ({b_lord})."
            )
        elif rel_bg == "friend" and rel_gb == "friend":
            bhakoot_cancelled = True
            bhakoot_cancel_reason = (
                f"Cancelled because Moon sign lords {b_lord} and {g_lord} are mutual friends."
            )
    gunas.append(
        GunaItem(
            key="bhakoot",
            name="Bhakoot",
            sanskrit_name="भकूट",
            max_points=7.0,
            obtained_points=bhakoot_pts,
            boy_value=boy_moon.rashi_name.split(" ")[0],
            girl_value=girl_moon.rashi_name.split(" ")[0],
            status=_status_for_score(bhakoot_pts, 7.0, dosha_cancelled=bhakoot_cancelled),
            description="Long-term emotional bond, family prosperity, and financial harmony.",
            impact=(
                "Strong emotional support, prosperity, and harmonious family growth."
                if not bhakoot_has_dosha
                else (
                    f"{bhakoot_dosha_name} axis noted, but classically cancelled."
                    if bhakoot_cancelled
                    else (
                        f"{bhakoot_dosha_name} axis formed; "
                        "financial/emotional alignment needs care."
                    )
                )
            ),
            has_dosha=bhakoot_has_dosha,
            dosha_cancelled=bhakoot_cancelled,
            cancellation_reason=bhakoot_cancel_reason,
        )
    )
    doshas.append(
        DoshaCheck(
            name="Bhakoot Dosha",
            present=bhakoot_has_dosha,
            cancelled=bhakoot_cancelled,
            severity=(
                "none"
                if not bhakoot_has_dosha
                else ("low" if bhakoot_cancelled else "moderate")
            ),
            detail=(
                f"Moon signs sit in a {bhakoot_dosha_name} relationship."
                if bhakoot_has_dosha
                else (
                    f"Moon signs sit in a favorable {bhakoot_pair[0]}/{bhakoot_pair[1]} "
                    "relationship."
                )
            ),
            cancellation_reason=bhakoot_cancel_reason,
        )
    )

    # 8. Nadi (8 pts)
    b_nadi = _get_nadi(b_nak)
    g_nadi = _get_nadi(g_nak)
    nadi_has_dosha = b_nadi == g_nadi
    nadi_pts = 0.0 if nadi_has_dosha else 8.0
    nadi_cancelled = False
    nadi_cancel_reason: Optional[str] = None
    if nadi_has_dosha:
        if b_rashi == g_rashi and b_nak != g_nak:
            nadi_cancelled = True
            nadi_cancel_reason = (
                "Cancelled: same Moon Rashi with different Nakshatras."
            )
        elif b_nak == g_nak and b_rashi != g_rashi:
            nadi_cancelled = True
            nadi_cancel_reason = (
                "Cancelled: same Nakshatra spanning different Moon Rashis."
            )
        elif b_nak == g_nak and b_rashi == g_rashi and boy_moon.pada != girl_moon.pada:
            nadi_cancelled = True
            nadi_cancel_reason = (
                f"Cancelled: same Nakshatra in different Padas "
                f"(Pada {boy_moon.pada} vs Pada {girl_moon.pada})."
            )
    gunas.append(
        GunaItem(
            key="nadi",
            name="Nadi",
            sanskrit_name="नाड़ी",
            max_points=8.0,
            obtained_points=nadi_pts,
            boy_value=b_nadi,
            girl_value=g_nadi,
            status=_status_for_score(nadi_pts, 8.0, dosha_cancelled=nadi_cancelled),
            description="Health, genetic/constitutional balance, progeny, and deep vitality.",
            impact=(
                "Distinct constitutional energies supporting vitality and family growth."
                if not nadi_has_dosha
                else (
                    f"Same {b_nadi} Nadi, but classical Nadi Parihara cancellation applies."
                    if nadi_cancelled
                    else (
                        f"Same {b_nadi} Nadi (Nadi Dosha) — "
                        "traditional review & health care advised."
                    )
                )
            ),
            has_dosha=nadi_has_dosha,
            dosha_cancelled=nadi_cancelled,
            cancellation_reason=nadi_cancel_reason,
        )
    )
    doshas.append(
        DoshaCheck(
            name="Nadi Dosha",
            present=nadi_has_dosha,
            cancelled=nadi_cancelled,
            severity=(
                "none"
                if not nadi_has_dosha
                else ("low" if nadi_cancelled else "high")
            ),
            detail=(
                f"Both charts share {b_nadi} Nadi ({boy_moon.nakshatra} / {girl_moon.nakshatra})."
                if nadi_has_dosha
                else f"Different Nadis ({b_nadi} vs {g_nadi}) — no Nadi Dosha."
            ),
            cancellation_reason=nadi_cancel_reason,
        )
    )

    return gunas, doshas


def _evaluate_manglik(chart: KundaliChartData) -> ManglikPersonDetail:
    mars = next(p for p in chart.planets if p.name == "Mars")
    moon = next((p for p in chart.planets if p.name == "Moon"), None)
    venus = next((p for p in chart.planets if p.name == "Venus"), None)
    jupiter = next((p for p in chart.planets if p.name == "Jupiter"), None)
    aspects = vedic_analysis.compute_house_aspects(chart.planets)

    dosha_houses = {1, 2, 4, 7, 8, 12}
    from_lagna = mars.house
    from_moon = ((mars.rashi_index - moon.rashi_index) % 12) + 1 if moon else None
    from_venus = ((mars.rashi_index - venus.rashi_index) % 12) + 1 if venus else None

    lagna_hit = from_lagna in dosha_houses
    moon_hit = from_moon in dosha_houses if from_moon is not None else False

    cancellations: List[str] = []
    if vedic_analysis._planet_dignity_label("Mars", mars.rashi_index) in ("own sign", "exalted"):
        cancellations.append(f"Mars is strong in {mars.rashi_name}")
    elif mars.rashi_index in (8, 11):
        cancellations.append(f"Mars occupies Jupiter's sign ({mars.rashi_name})")
    if jupiter and (jupiter.house == mars.house or "Jupiter" in aspects.get(mars.house, [])):
        cancellations.append("Jupiter joins or aspects Mars, softening intensity")
    h7 = next(h for h in chart.houses if h.house_number == 7)
    if "Jupiter" in aspects.get(7, []) or any(p.rstrip("*") == "Jupiter" for p in h7.planets):
        cancellations.append("Jupiter protects the 7th house")

    if not lagna_hit and not moon_hit:
        return ManglikPersonDetail(
            status="Non-Manglik",
            is_manglik=False,
            is_cancelled=False,
            mars_house_from_lagna=from_lagna,
            mars_house_from_moon=from_moon,
            mars_house_from_venus=from_venus,
            mars_rashi=mars.rashi_name,
            cancellations=cancellations,
        )
    if lagna_hit and cancellations:
        return ManglikPersonDetail(
            status="Mild / Cancelled Manglik",
            is_manglik=True,
            is_cancelled=True,
            mars_house_from_lagna=from_lagna,
            mars_house_from_moon=from_moon,
            mars_house_from_venus=from_venus,
            mars_rashi=mars.rashi_name,
            cancellations=cancellations,
        )
    if lagna_hit:
        return ManglikPersonDetail(
            status="Manglik",
            is_manglik=True,
            is_cancelled=False,
            mars_house_from_lagna=from_lagna,
            mars_house_from_moon=from_moon,
            mars_house_from_venus=from_venus,
            mars_rashi=mars.rashi_name,
            cancellations=cancellations,
        )
    return ManglikPersonDetail(
        status="Mild Chandra-Manglik",
        is_manglik=False,
        is_cancelled=True,
        mars_house_from_lagna=from_lagna,
        mars_house_from_moon=from_moon,
        mars_house_from_venus=from_venus,
        mars_rashi=mars.rashi_name,
        cancellations=cancellations,
    )


def _compare_manglik(
    boy_name: str,
    girl_name: str,
    boy_chart: KundaliChartData,
    girl_chart: KundaliChartData,
) -> ManglikComparison:
    boy_m = _evaluate_manglik(boy_chart)
    girl_m = _evaluate_manglik(girl_chart)

    b_active = boy_m.is_manglik and not boy_m.is_cancelled
    g_active = girl_m.is_manglik and not girl_m.is_cancelled

    if not b_active and not g_active:
        compatible = True
        verdict = "Compatible (No Active Manglik Mismatch)"
        summary = (
            "Neither chart carries an uncancelled Lagna Mangal Dosha, so Mars energy "
            "poses no classical barrier to marriage harmony."
        )
    elif b_active and g_active:
        compatible = True
        verdict = "Compatible (Mutual Manglik Cancellation)"
        summary = (
            f"Both {boy_name} and {girl_name} are Manglik, which classically balances "
            "and cancels Mangal Dosha between the partners."
        )
    else:
        compatible = False
        who = boy_name if b_active else girl_name
        other = girl_name if b_active else boy_name
        verdict = "Manglik Mismatch — Review Recommended"
        summary = (
            f"{who} carries an active Mangal Dosha while {other} does not. "
            "In traditional Jyotish this calls for checking D9 Navamsa, 7th-lord strength, "
            "and Jupiter's protection before deciding."
        )

    return ManglikComparison(
        boy=boy_m,
        girl=girl_m,
        compatible=compatible,
        verdict=verdict,
        summary=summary,
    )


def _verdict_for_score(total: float, nadi_uncancelled: bool, manglik_compatible: bool) -> str:
    if total >= 28 and not nadi_uncancelled and manglik_compatible:
        return "Excellent Match"
    if total >= 25:
        return "Very Good Match" if not nadi_uncancelled else "Good Match (Nadi Check Advised)"
    if total >= 18:
        return "Good Match" if manglik_compatible else "Average Match (Manglik Review)"
    return "Challenging Match"


def _build_navamsa_summary(
    boy_name: str,
    girl_name: str,
    boy_chart: KundaliChartData,
    girl_chart: KundaliChartData,
) -> str:
    b_d9 = boy_chart.lagna.navamsa_rashi_name
    g_d9 = girl_chart.lagna.navamsa_rashi_name
    b_d9_lord = vedic_analysis.RASHI_LORDS[boy_chart.lagna.navamsa_rashi_index]
    g_d9_lord = vedic_analysis.RASHI_LORDS[girl_chart.lagna.navamsa_rashi_index]
    rel_bg = _relation(b_d9_lord, g_d9_lord)
    rel_gb = _relation(g_d9_lord, b_d9_lord)

    if b_d9_lord == g_d9_lord or (rel_bg == "friend" and rel_gb == "friend"):
        tone = "mutually supportive inner alignment for long-term marriage growth"
    elif "enemy" in (rel_bg, rel_gb):
        tone = "distinct inner expectations that thrive on steady patience and clarity"
    else:
        tone = "balanced Navamsa rapport that matures well over time"

    return (
        f"{boy_name}'s D9 Navamsa Lagna is {b_d9} (lord {b_d9_lord}) and "
        f"{girl_name}'s is {g_d9} (lord {g_d9_lord}) — showing {tone}."
    )


def _current_maha(chart: KundaliChartData) -> str:
    maha = next((m for m in chart.mahadashas if m.is_current), None)
    if not maha:
        return "current life phase"
    antar = next((a for a in maha.antardashas if a.is_current), None)
    return f"{maha.lord}/{antar.lord}" if antar else maha.lord


def _build_builtin_analysis(
    boy_name: str,
    girl_name: str,
    total_score: float,
    verdict: str,
    gunas: List[GunaItem],
    manglik: ManglikComparison,
    doshas: List[DoshaCheck],
    navamsa_summary: str,
    boy_chart: KundaliChartData,
    girl_chart: KundaliChartData,
    fallback_reason: Optional[str] = None,
) -> MatchAnalysis:
    by_key = {g.key: g for g in gunas}
    strengths: List[str] = []
    challenges: List[str] = []

    for g in gunas:
        if g.status == "favorable":
            strengths.append(
                f"{g.name} ({g.obtained_points:g}/{g.max_points:g}): {g.impact}"
            )
        elif g.status == "challenging":
            challenges.append(
                f"{g.name} ({g.obtained_points:g}/{g.max_points:g}): {g.impact}"
            )
        elif g.has_dosha and g.dosha_cancelled:
            challenges.append(
                f"{g.name} ({g.obtained_points:g}/{g.max_points:g}, Cancelled): "
                f"{g.cancellation_reason}"
            )

    if manglik.compatible:
        strengths.append(f"Manglik Check: {manglik.verdict}.")
    else:
        challenges.append(f"Manglik Check: {manglik.summary}")

    if not strengths:
        strengths.append(
            "Both charts bring complementary life lessons that reward open communication."
        )
    if not challenges:
        challenges.append("No major classical Doshas stand out; keep nurturing mutual respect.")

    active_doshas = [d for d in doshas if d.present and not d.cancelled]
    remedies: List[str] = [
        "Focus on honest emotional check-ins and shared financial planning during the early years.",
        "Honor each other's communication pace before making major family decisions.",
    ]
    if any(d.name == "Nadi Dosha" for d in active_doshas):
        remedies.append(
            "For active Nadi Dosha, traditional guidance recommends health/compatibility "
            "review and Maha Mrityunjaya or Vishnu Sahasranama prayers."
        )
    if not manglik.compatible:
        remedies.append(
            "For Manglik mismatch, practice patience around conflict and consider consulting "
            "a Vedic astrologer for personalized D9 and Kumbh Vivah/Mangal Shanti guidance."
        )
    if any(d.name == "Bhakoot Dosha" for d in active_doshas):
        remedies.append(
            "Set clear budgets and expectations together to harmonize the Moon-sign Bhakoot axis."
        )

    b_dasha = _current_maha(boy_chart)
    g_dasha = _current_maha(girl_chart)

    threshold_note = (
        "That meets and exceeds the traditional 18-point threshold."
        if total_score >= 18
        else "That sits below the traditional 18-point benchmark, so deeper chart review helps."
    )
    pct = round((total_score / 36.0) * 100, 1)
    return MatchAnalysis(
        headline=f"{boy_name} & {girl_name} — {total_score:g}/36 Gunas ({pct}%) · {verdict}",
        verdict=verdict,
        verdict_summary=(
            f"Overall Ashtakoota score is {total_score:g} out of 36 ({pct}%). "
            f"{threshold_note} {manglik.verdict}."
        ),
        relationship_strengths=strengths[:5],
        potential_challenges=challenges[:5],
        emotional_compatibility=(
            f"Bhakoot ({by_key['bhakoot'].obtained_points:g}/7) and Yoni "
            f"({by_key['yoni'].obtained_points:g}/4) reflect emotional warmth and comfort: "
            f"{by_key['bhakoot'].impact} {by_key['yoni'].impact}"
        ),
        communication_and_values=(
            f"Graha Maitri ({by_key['maitri'].obtained_points:g}/5) and Gana "
            f"({by_key['gana'].obtained_points:g}/6) govern mindset and disagreements: "
            f"{by_key['maitri'].impact} {by_key['gana'].impact}"
        ),
        family_and_longevity=(
            f"Nadi ({by_key['nadi'].obtained_points:g}/8) and Tara "
            f"({by_key['tara'].obtained_points:g}/3) speak to vitality and family stability: "
            f"{by_key['nadi'].impact} {navamsa_summary}"
        ),
        dasha_harmony=(
            f"Currently, {boy_name} is in {b_dasha} Dasha and {girl_name} is in {g_dasha} Dasha. "
            "Comparing active planetary chapters helps align career, relocation, and family timing."
        ),
        remedies_and_guidance=remedies[:5],
        generated_by="builtin",
        fallback_reason=fallback_reason,
    )


async def _generate_match_analysis(
    boy_name: str,
    girl_name: str,
    total_score: float,
    verdict: str,
    gunas: List[GunaItem],
    manglik: ManglikComparison,
    doshas: List[DoshaCheck],
    navamsa_summary: str,
    boy_chart: KundaliChartData,
    girl_chart: KundaliChartData,
) -> MatchAnalysis:
    settings = get_settings()
    if settings.gemini_api_key:
        payload_ctx = {
            "boy_name": boy_name,
            "girl_name": girl_name,
            "total_score": total_score,
            "max_score": 36,
            "verdict": verdict,
            "gunas": [g.model_dump() for g in gunas],
            "manglik": manglik.model_dump(),
            "doshas": [d.model_dump() for d in doshas],
            "navamsa_summary": navamsa_summary,
            "boy_lagna": boy_chart.lagna.rashi_name,
            "girl_lagna": girl_chart.lagna.rashi_name,
            "boy_current_dasha": _current_maha(boy_chart),
            "girl_current_dasha": _current_maha(girl_chart),
            "boy_d9_lagna": boy_chart.lagna.navamsa_rashi_name,
            "girl_d9_lagna": girl_chart.lagna.navamsa_rashi_name,
        }
        prompt = (
            "You are a warm, experienced Vedic (Jyotish) astrologer writing a complete, balanced "
            "Kundali Milan (marriage compatibility) report in clear everyday English.\n"
            f"Pre-computed Ashtakoota, Manglik, Dosha, D9 & Dasha JSON:\n"
            f"{json.dumps(payload_ctx, indent=2)}\n\n"
            "STRICT ACCURACY RULES:\n"
            "- DO NOT change, round differently, invent, or contradict ANY Guna score, "
            "total_score, Dosha status, cancellation, or Manglik result in the JSON above.\n"
            "- Every claim must trace directly to the exact values in the JSON (never invent "
            "extra Doshas like Kaal Sarp or Pitra Dosha that are not in the data).\n"
            "- Write clearly with zero '**' or '#' markdown syntax.\n"
            "- Be honest, nuanced, and constructive—mention real strengths AND realistic friction "
            "points (especially any uncancelled Nadi/Bhakoot/Gana Dosha or Manglik mismatch).\n"
            "- Note classical cancellations clearly whenever dosha_cancelled is true.\n"
            "- Give practical, grounded remedies and relationship guidance."
        )
        pct = round((total_score / 36.0) * 100, 1)
        locked_headline = (
            f"{boy_name} & {girl_name} — {total_score:g}/36 Gunas ({pct}%) · {verdict}"
        )
        fallback_reason: Optional[str] = None
        try:
            raw = await asyncio.wait_for(
                asyncio.to_thread(
                    rectification_service._call_gemini_json,
                    prompt,
                    _GeminiMatchAnalysisPayload,
                ),
                timeout=18.0,
            )
            if raw:
                parsed = _GeminiMatchAnalysisPayload.model_validate_json(raw)
                return MatchAnalysis(
                    headline=locked_headline,
                    verdict=verdict,
                    verdict_summary=parsed.verdict_summary,
                    relationship_strengths=parsed.relationship_strengths,
                    potential_challenges=parsed.potential_challenges,
                    emotional_compatibility=parsed.emotional_compatibility,
                    communication_and_values=parsed.communication_and_values,
                    family_and_longevity=parsed.family_and_longevity,
                    dasha_harmony=parsed.dasha_harmony,
                    remedies_and_guidance=parsed.remedies_and_guidance,
                    generated_by="gemini",
                )
            fallback_reason = "Gemini returned an empty response; showing Built-in Engine analysis."
        except asyncio.TimeoutError:
            logger.warning("Gemini match analysis timed out for %s & %s", boy_name, girl_name)
            fallback_reason = (
                "Gemini took too long to respond; showing Built-in Engine analysis."
            )
        except Exception as exc:
            logger.warning("Gemini match analysis failed (%s): %s", type(exc).__name__, exc)
            fallback_reason = rectification_service._format_gemini_fallback_reason(exc)

        return _build_builtin_analysis(
            boy_name,
            girl_name,
            total_score,
            verdict,
            gunas,
            manglik,
            doshas,
            navamsa_summary,
            boy_chart,
            girl_chart,
            fallback_reason=fallback_reason,
        )

    return _build_builtin_analysis(
        boy_name,
        girl_name,
        total_score,
        verdict,
        gunas,
        manglik,
        doshas,
        navamsa_summary,
        boy_chart,
        girl_chart,
    )


async def build_match_report(
    boy_name: str,
    girl_name: str,
    boy_chart: KundaliChartData,
    girl_chart: KundaliChartData,
) -> KundaliMatchReport:
    """Compute the full Ashtakoota Guna Milan, Manglik, Dosha, and narrative analysis report."""
    gunas, doshas = _compute_gunas(boy_chart, girl_chart)
    total_score = round(sum(g.obtained_points for g in gunas), 1)
    manglik = _compare_manglik(boy_name, girl_name, boy_chart, girl_chart)
    if not manglik.compatible:
        doshas.append(
            DoshaCheck(
                name="Manglik Mismatch",
                present=True,
                cancelled=False,
                severity="moderate",
                detail=manglik.summary,
            )
        )
    elif manglik.boy.is_manglik and manglik.girl.is_manglik:
        doshas.append(
            DoshaCheck(
                name="Mangal Dosha",
                present=True,
                cancelled=True,
                severity="low",
                detail="Mangal Dosha appears in both charts.",
                cancellation_reason="Mutually balanced and cancelled (both partners Manglik).",
            )
        )

    nadi_uncancelled = any(d.name == "Nadi Dosha" and d.present and not d.cancelled for d in doshas)
    verdict = _verdict_for_score(total_score, nadi_uncancelled, manglik.compatible)
    navamsa_summary = _build_navamsa_summary(boy_name, girl_name, boy_chart, girl_chart)

    boy_moon = next(p for p in boy_chart.planets if p.name == "Moon")
    girl_moon = next(p for p in girl_chart.planets if p.name == "Moon")

    analysis = await _generate_match_analysis(
        boy_name=boy_name,
        girl_name=girl_name,
        total_score=total_score,
        verdict=verdict,
        gunas=gunas,
        manglik=manglik,
        doshas=doshas,
        navamsa_summary=navamsa_summary,
        boy_chart=boy_chart,
        girl_chart=girl_chart,
    )

    return KundaliMatchReport(
        total_score=total_score,
        max_score=36.0,
        percentage=round((total_score / 36.0) * 100, 1),
        verdict=verdict,
        gunas=gunas,
        manglik=manglik,
        doshas=doshas,
        navamsa_summary=navamsa_summary,
        boy_moon_summary=(
            f"{boy_moon.rashi_name} · {boy_moon.nakshatra} (Pada {boy_moon.pada})"
        ),
        girl_moon_summary=(
            f"{girl_moon.rashi_name} · {girl_moon.nakshatra} (Pada {girl_moon.pada})"
        ),
        analysis=analysis,
    )


async def _resolve_person(
    db: AsyncSession,
    user_id: UUID,
    person: MatchPersonInput,
    save_profile: bool,
    role_label: str,
) -> Tuple[Optional[UUID], MatchPersonSnapshot]:
    if person.profile_id is not None:
        profile = await birth_profile_service.get_birth_profile(db, user_id, person.profile_id)
        return profile.id, MatchPersonSnapshot(
            name=profile.name,
            birth_date=profile.birth_date,
            birth_time=profile.birth_time,
            place_name=profile.place_name,
            latitude=profile.latitude,
            longitude=profile.longitude,
            timezone_offset=profile.timezone_offset,
            ayanamsa=profile.ayanamsa,
        )

    assert person.name is not None
    assert person.birth_date is not None
    assert person.birth_time is not None
    assert person.place_name is not None

    clean_place = person.place_name.strip()
    lat = person.latitude
    lon = person.longitude
    tz = person.timezone_offset
    if lat is None or lon is None or tz is None:
        resolved = await place_service.resolve_place_coordinates(
            clean_place,
            target_date=person.birth_date,
            target_time=person.birth_time,
        )
        if resolved is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=(
                    f"Could not resolve coordinates for {role_label}'s birth place "
                    f"('{clean_place}'). Please select a suggested city or enter coordinates."
                ),
            )
        clean_place = resolved.place_name
        if lat is None:
            lat = resolved.latitude
        if lon is None:
            lon = resolved.longitude
        if tz is None:
            tz = resolved.timezone_offset

    profile_id: Optional[UUID] = None
    if save_profile:
        created = await birth_profile_service.create_birth_profile(
            db,
            user_id,
            BirthProfileCreate(
                name=person.name.strip(),
                birth_date=person.birth_date,
                birth_time=person.birth_time,
                place_name=clean_place,
                latitude=lat,
                longitude=lon,
                timezone_offset=tz,
                ayanamsa=person.ayanamsa.strip().upper(),
            ),
        )
        profile_id = created.id

    return profile_id, MatchPersonSnapshot(
        name=person.name.strip(),
        birth_date=person.birth_date,
        birth_time=person.birth_time,
        place_name=clean_place,
        latitude=lat,
        longitude=lon,
        timezone_offset=tz,
        ayanamsa=person.ayanamsa.strip().upper(),
    )


def _to_response(row: KundaliMatch) -> KundaliMatchResponse:
    return KundaliMatchResponse(
        id=row.id,
        boy_profile_id=row.boy_profile_id,
        girl_profile_id=row.girl_profile_id,
        boy_name=row.boy_name,
        girl_name=row.girl_name,
        boy_input=MatchPersonSnapshot.model_validate(row.boy_input_json),
        girl_input=MatchPersonSnapshot.model_validate(row.girl_input_json),
        boy_chart=KundaliChartData.model_validate(row.boy_chart_json),
        girl_chart=KundaliChartData.model_validate(row.girl_chart_json),
        total_score=row.total_score,
        max_score=row.max_score,
        verdict=row.verdict,
        report=KundaliMatchReport.model_validate(row.report_json),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_list_item(row: KundaliMatch) -> KundaliMatchListItem:
    report = row.report_json or {}
    manglik = report.get("manglik") or {}
    return KundaliMatchListItem(
        id=row.id,
        boy_name=row.boy_name,
        girl_name=row.girl_name,
        total_score=row.total_score,
        max_score=row.max_score,
        percentage=round((row.total_score / row.max_score) * 100, 1) if row.max_score else 0.0,
        verdict=row.verdict,
        manglik_compatible=bool(manglik.get("compatible", True)),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def _get_owned_match(
    db: AsyncSession,
    user_id: UUID,
    match_id: UUID,
) -> KundaliMatch:
    row = await db.scalar(
        select(KundaliMatch).where(
            KundaliMatch.id == match_id,
            KundaliMatch.user_id == user_id,
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Kundali match not found.",
        )
    return row


def _calc_chart_threadsafe(snap: MatchPersonSnapshot) -> KundaliChartData:
    with _SWE_LOCK:
        return kundali_service.calculate_kundali(
            birth_date=snap.birth_date,
            birth_time=snap.birth_time,
            place_name=snap.place_name,
            latitude=snap.latitude,
            longitude=snap.longitude,
            timezone_offset=snap.timezone_offset,
            ayanamsa=snap.ayanamsa,
        )


async def create_match(
    db: AsyncSession,
    user_id: UUID,
    payload: KundaliMatchCreate,
) -> KundaliMatchResponse:
    """Resolve both partners, generate their Kundalis, match all 8 Gunas, and persist."""
    boy_profile_id, boy_snap = await _resolve_person(
        db, user_id, payload.boy, payload.save_profiles, "boy"
    )
    girl_profile_id, girl_snap = await _resolve_person(
        db, user_id, payload.girl, payload.save_profiles, "girl"
    )

    boy_chart = await asyncio.to_thread(_calc_chart_threadsafe, boy_snap)
    girl_chart = await asyncio.to_thread(_calc_chart_threadsafe, girl_snap)

    report = await build_match_report(
        boy_name=boy_snap.name,
        girl_name=girl_snap.name,
        boy_chart=boy_chart,
        girl_chart=girl_chart,
    )

    row = KundaliMatch(
        user_id=user_id,
        boy_profile_id=boy_profile_id,
        girl_profile_id=girl_profile_id,
        boy_name=boy_snap.name,
        girl_name=girl_snap.name,
        boy_input_json=boy_snap.model_dump(mode="json"),
        girl_input_json=girl_snap.model_dump(mode="json"),
        boy_chart_json=boy_chart.model_dump(mode="json"),
        girl_chart_json=girl_chart.model_dump(mode="json"),
        total_score=report.total_score,
        max_score=report.max_score,
        verdict=report.verdict,
        report_json=report.model_dump(mode="json"),
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _to_response(row)


async def list_matches(db: AsyncSession, user_id: UUID) -> List[KundaliMatchListItem]:
    rows = await db.scalars(
        select(KundaliMatch)
        .where(KundaliMatch.user_id == user_id)
        .order_by(KundaliMatch.updated_at.desc())
    )
    return [_to_list_item(r) for r in rows.all()]


async def get_match(
    db: AsyncSession,
    user_id: UUID,
    match_id: UUID,
) -> KundaliMatchResponse:
    row = await _get_owned_match(db, user_id, match_id)
    return _to_response(row)


async def refresh_match_analysis(
    db: AsyncSession,
    user_id: UUID,
    match_id: UUID,
) -> KundaliMatchResponse:
    row = await _get_owned_match(db, user_id, match_id)
    boy_chart = KundaliChartData.model_validate(row.boy_chart_json)
    girl_chart = KundaliChartData.model_validate(row.girl_chart_json)
    report = await build_match_report(
        boy_name=row.boy_name,
        girl_name=row.girl_name,
        boy_chart=boy_chart,
        girl_chart=girl_chart,
    )
    row.total_score = report.total_score
    row.verdict = report.verdict
    row.report_json = report.model_dump(mode="json")
    await db.commit()
    await db.refresh(row)
    return _to_response(row)


async def delete_match(db: AsyncSession, user_id: UUID, match_id: UUID) -> None:
    row = await _get_owned_match(db, user_id, match_id)
    await db.delete(row)
    await db.commit()
