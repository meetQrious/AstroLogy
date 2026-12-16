import asyncio
from datetime import date, datetime, time
from functools import lru_cache
from typing import List, Optional, Tuple
from zoneinfo import ZoneInfo

from geopy.geocoders import Nominatim
from timezonefinder import TimezoneFinder

from app.schemas.kundali import PlaceCandidate

# Fast offline fallback table for common cities and tests without external network access.
_BUILTIN_PLACES: List[Tuple[str, float, float, str]] = [
    ("Ahmedabad, Gujarat, India", 23.0225, 72.5714, "Asia/Kolkata"),
    ("Mumbai, Maharashtra, India", 19.0760, 72.8777, "Asia/Kolkata"),
    ("New Delhi, Delhi, India", 28.6139, 77.2090, "Asia/Kolkata"),
    ("Bengaluru, Karnataka, India", 12.9716, 77.5946, "Asia/Kolkata"),
    ("Chennai, Tamil Nadu, India", 13.0827, 80.2707, "Asia/Kolkata"),
    ("Kolkata, West Bengal, India", 22.5726, 88.3639, "Asia/Kolkata"),
    ("Hyderabad, Telangana, India", 17.3850, 78.4867, "Asia/Kolkata"),
    ("Pune, Maharashtra, India", 18.5204, 73.8567, "Asia/Kolkata"),
    ("Jaipur, Rajasthan, India", 26.9124, 75.7873, "Asia/Kolkata"),
    ("Surat, Gujarat, India", 21.1702, 72.8311, "Asia/Kolkata"),
    ("Vadodara, Gujarat, India", 22.3072, 73.1812, "Asia/Kolkata"),
    ("Lucknow, Uttar Pradesh, India", 26.8467, 80.9462, "Asia/Kolkata"),
    ("Varanasi, Uttar Pradesh, India", 25.3176, 82.9739, "Asia/Kolkata"),
    ("London, United Kingdom", 51.5074, -0.1278, "Europe/London"),
    ("New York, NY, USA", 40.7128, -74.0060, "America/New_York"),
    ("Los Angeles, CA, USA", 34.0522, -118.2437, "America/Los_Angeles"),
    ("Toronto, Canada", 43.6532, -79.3832, "America/Toronto"),
    ("Dubai, United Arab Emirates", 25.2048, 55.2708, "Asia/Dubai"),
    ("Singapore", 1.3521, 103.8198, "Asia/Singapore"),
    ("Sydney, Australia", -33.8688, 151.2093, "Australia/Sydney"),
]


@lru_cache(maxsize=1)
def _get_timezone_finder() -> TimezoneFinder:
    return TimezoneFinder()


def compute_utc_offset(
    timezone_name: str,
    target_date: Optional[date] = None,
    target_time: Optional[time] = None,
) -> float:
    """Compute UTC offset in hours for a timezone on a specific date/time."""
    ref_date = target_date or date(2000, 1, 1)
    ref_time = target_time or time(12, 0)
    try:
        tz = ZoneInfo(timezone_name)
        dt = datetime.combine(ref_date, ref_time, tzinfo=tz)
        offset = dt.utcoffset()
        if offset is not None:
            return round(offset.total_seconds() / 3600.0, 2)
    except Exception:
        pass
    return 5.5


def _search_builtin_places(
    query: str,
    target_date: Optional[date],
    target_time: Optional[time],
) -> List[PlaceCandidate]:
    q = query.strip().lower()
    if not q:
        return []
    matches: List[PlaceCandidate] = []
    for name, lat, lon, tz_name in _BUILTIN_PLACES:
        if q in name.lower():
            matches.append(
                PlaceCandidate(
                    place_name=name,
                    latitude=lat,
                    longitude=lon,
                    timezone_name=tz_name,
                    timezone_offset=compute_utc_offset(tz_name, target_date, target_time),
                )
            )
    return matches[:5]


def _nominatim_lookup(
    query: str,
    target_date: Optional[date],
    target_time: Optional[time],
) -> List[PlaceCandidate]:
    geolocator = Nominatim(user_agent="astrology-ai-kundali/0.1", timeout=4)
    tf = _get_timezone_finder()
    locations = geolocator.geocode(query, exactly_one=False, limit=5, addressdetails=False)
    if not locations:
        return []

    candidates: List[PlaceCandidate] = []
    for loc in locations:
        lat = float(loc.latitude)
        lon = float(loc.longitude)
        tz_name = tf.timezone_at(lat=lat, lng=lon) or "UTC"
        candidates.append(
            PlaceCandidate(
                place_name=loc.address,
                latitude=round(lat, 4),
                longitude=round(lon, 4),
                timezone_name=tz_name,
                timezone_offset=compute_utc_offset(tz_name, target_date, target_time),
            )
        )
    return candidates


async def search_places(
    query: str,
    target_date: Optional[date] = None,
    target_time: Optional[time] = None,
) -> List[PlaceCandidate]:
    """Search for matching birth places using built-in cities and Nominatim fallback."""
    builtin = _search_builtin_places(query, target_date, target_time)
    if builtin:
        return builtin

    try:
        remote = await asyncio.to_thread(_nominatim_lookup, query, target_date, target_time)
        if remote:
            return remote
    except Exception:
        pass
    return []


async def resolve_place_coordinates(
    place_name: str,
    target_date: Optional[date] = None,
    target_time: Optional[time] = None,
) -> Optional[PlaceCandidate]:
    """Resolve the best matching place candidate for automatic coordinate lookup."""
    results = await search_places(place_name, target_date=target_date, target_time=target_time)
    return results[0] if results else None
