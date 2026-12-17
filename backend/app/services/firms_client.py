"""NASA FIRMS (Fire Information for Resource Management System) API client and parser.

Official API reference: https://firms.modaps.eosdis.nasa.gov/api/area/
Supports VIIRS S-NPP, VIIRS NOAA-20, and MODIS NRT/Standard Processing CSV feeds.
"""

import csv
import hashlib
import io
import math
from datetime import datetime, timezone
from typing import Any

import httpx
from loguru import logger

from backend.app.core.config import get_settings

# Documented industrial / persistent non-wildfire thermal sources in Tunisia
# (oil/gas flares, heavy chemical complexes, cement/steel kilns)
KNOWN_INDUSTRIAL_THERMAL_SITES = [
    {"name": "El Borma Oilfield Flares", "lat": 31.683, "lon": 9.183, "radius_km": 6.0},
    {"name": "Gabes Chemical Complex", "lat": 33.912, "lon": 10.092, "radius_km": 3.5},
    {"name": "Skhira Oil Terminal", "lat": 34.302, "lon": 10.095, "radius_km": 3.0},
    {"name": "Menzel Bourguiba Steelworks", "lat": 37.155, "lon": 9.795, "radius_km": 2.5},
    {"name": "Enfidha / Djebel Oust Cement", "lat": 36.555, "lon": 10.055, "radius_km": 2.0},
]


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def normalize_confidence(raw_conf: Any) -> tuple[str, float]:
    """Normalize VIIRS categorical ('l','n','h') or MODIS numeric (0-100) confidence."""
    s = str(raw_conf or "").strip().lower()
    if s in ("h", "high"):
        return "high", 90.0
    if s in ("n", "nominal", "medium", "m"):
        return "nominal", 65.0
    if s in ("l", "low"):
        return "low", 25.0
    try:
        val = float(s)
        val = max(0.0, min(100.0, val))
        if val >= 75.0:
            return "high", val
        if val >= 40.0:
            return "nominal", val
        return "low", val
    except ValueError:
        return "nominal", 50.0


def classify_thermal_anomaly(
    lat: float,
    lon: float,
    confidence_numeric: float,
    frp: float,
    daynight: str,
) -> tuple[str, str]:
    """Apply documented filtering strategy separating wildfire candidates from non-wildfire thermal anomalies.

    Returns (observation_type, thermal_filter_flag).
    """
    for site in KNOWN_INDUSTRIAL_THERMAL_SITES:
        if haversine_km(lat, lon, site["lat"], site["lon"]) <= site["radius_km"]:
            return "filtered_non_wildfire_thermal", "industrial_flare_suspect"

    if confidence_numeric < 35.0 and frp < 2.5:
        return "filtered_non_wildfire_thermal", "low_confidence_thermal"

    if daynight == "D" and frp < 3.0 and confidence_numeric < 55.0:
        return "satellite_thermal_anomaly", "agricultural_burn_suspect"

    return "satellite_thermal_anomaly", "valid_candidate"


def parse_firms_csv(
    csv_text: str,
    default_source: str = "VIIRS_SNPP_NRT",
    data_origin: str = "real_observation",
) -> tuple[list[dict[str, Any]], list[str]]:
    """Parse and validate NASA FIRMS CSV rows into normalized observation dicts."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    rows: list[dict[str, Any]] = []
    errors: list[str] = []

    for idx, raw in enumerate(reader, start=1):
        try:
            lat = float(raw.get("latitude", ""))
            lon = float(raw.get("longitude", ""))
            if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
                errors.append(f"Row {idx}: out-of-range coordinates ({lat}, {lon})")
                continue

            acq_date = (raw.get("acq_date") or "").strip()
            acq_time = (raw.get("acq_time") or "0000").strip().zfill(4)
            dt = datetime.strptime(f"{acq_date} {acq_time}", "%Y-%m-%d %H%M").replace(
                tzinfo=timezone.utc
            )

            brightness_raw = raw.get("brightness") or raw.get("bright_ti4") or "310.0"
            brightness = float(brightness_raw)
            bright_t31_raw = raw.get("bright_t31") or raw.get("bright_ti5")
            bright_t31 = float(bright_t31_raw) if bright_t31_raw not in (None, "") else None
            frp = float(raw.get("frp") or 0.0)
            if frp < 0:
                frp = 0.0

            conf_label, conf_num = normalize_confidence(raw.get("confidence"))
            satellite = (raw.get("satellite") or ("N" if "VIIRS" in default_source else "Aqua")).strip()
            instrument = (raw.get("instrument") or ("VIIRS" if "VIIRS" in default_source else "MODIS")).strip()
            daynight = (raw.get("daynight") or "D").strip().upper()[:1] or "D"

            obs_type, filter_flag = classify_thermal_anomaly(
                lat=lat,
                lon=lon,
                confidence_numeric=conf_num,
                frp=frp,
                daynight=daynight,
            )

            uid_seed = f"{data_origin}|{lat:.5f}|{lon:.5f}|{acq_date}|{acq_time}|{satellite}|{instrument}"
            external_id = hashlib.sha256(uid_seed.encode("utf-8")).hexdigest()[:32]

            rows.append(
                {
                    "external_id": external_id,
                    "latitude": lat,
                    "longitude": lon,
                    "acq_date": acq_date,
                    "acq_time": acq_time,
                    "acq_datetime": dt,
                    "satellite": satellite,
                    "instrument": instrument,
                    "confidence": conf_label,
                    "confidence_numeric": conf_num,
                    "brightness": brightness,
                    "bright_t31": bright_t31,
                    "frp": frp,
                    "scan": float(raw["scan"]) if raw.get("scan") else None,
                    "track": float(raw["track"]) if raw.get("track") else None,
                    "daynight": daynight,
                    "observation_type": obs_type,
                    "is_confirmed_incident": False,
                    "thermal_filter_flag": filter_flag,
                    "data_origin": data_origin,
                }
            )
        except Exception as exc:
            errors.append(f"Row {idx}: {exc}")
    return rows, errors


class NasaFirmsClient:
    """Client for official NASA FIRMS Area API."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return self.settings.firms_configured

    async def fetch_area_observations(
        self,
        west: float = 7.5,
        south: float = 30.2,
        east: float = 11.6,
        north: float = 37.6,
        day_range: int = 5,
        source: str | None = None,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        if not self.is_configured():
            raise RuntimeError(
                "NASA_FIRMS_MAP_KEY is not configured. Add a valid MAP_KEY to .env or upload a FIRMS CSV."
            )

        src = source or self.settings.nasa_firms_default_source
        day_range = max(1, min(10, day_range))
        area = f"{west},{south},{east},{north}"
        url = (
            f"{self.settings.nasa_firms_base_url.rstrip('/')}/area/csv/"
            f"{self.settings.nasa_firms_map_key.strip()}/{src}/{area}/{day_range}"
        )

        logger.info("Requesting NASA FIRMS observations for area={} source={} days={}", area, src, day_range)
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            text = resp.text

        if "Invalid MAP_KEY" in text or "exceeded" in text.lower():
            raise RuntimeError(f"NASA FIRMS API rejected request: {text[:160]}")

        return parse_firms_csv(text, default_source=src, data_origin="real_observation")
