"""Deterministic, clearly labeled demonstration dataset generator for Tunisia.

All generated records carry data_origin='simulated_demonstration' and
is_confirmed_incident=False so they can never be confused with real satellite
or meteorological observations.
"""

import hashlib
import math
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np

from backend.app.services.era5_client import compute_vpd_kpa
from backend.app.services.firms_client import (
    KNOWN_INDUSTRIAL_THERMAL_SITES,
    classify_thermal_anomaly,
)


def _regional_climate_profile(bioclimatic_zone: str, lat: float) -> dict[str, float]:
    z = bioclimatic_zone.lower()
    if "humid" in z and "semi" not in z:
        return {"t_mean": 18.2, "t_amp": 9.8, "rh_base": 68.0, "rain_prob": 0.24, "sm_base": 0.29, "wind_base": 4.2}
    if "sub-humid" in z:
        return {"t_mean": 19.4, "t_amp": 10.2, "rh_base": 62.0, "rain_prob": 0.18, "sm_base": 0.24, "wind_base": 4.6}
    if "semi-arid" in z:
        return {"t_mean": 20.8, "t_amp": 11.4, "rh_base": 52.0, "rain_prob": 0.11, "sm_base": 0.17, "wind_base": 4.4}
    if "arid" in z and "hyper" not in z:
        return {"t_mean": 22.3, "t_amp": 12.1, "rh_base": 44.0, "rain_prob": 0.06, "sm_base": 0.12, "wind_base": 4.8}
    return {"t_mean": 23.8, "t_amp": 13.0, "rh_base": 33.0, "rain_prob": 0.02, "sm_base": 0.07, "wind_base": 5.1}


def generate_demonstration_weather_and_fires(
    regions: list[Any],
    reference_now: datetime | None = None,
    days_weather: int = 365,
    seed: int = 42,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate 365 days of regional weather + multi-year fire observations (2022-2026) for Tunisia."""
    rng = np.random.default_rng(seed)
    now = (reference_now or datetime.now(timezone.utc)).replace(
        hour=12, minute=0, second=0, microsecond=0
    )

    weather_rows: list[dict[str, Any]] = []
    fire_rows: list[dict[str, Any]] = []

    # Track daily weather per region for realistic fire occurrence coupling
    region_daily_states: dict[int, list[dict[str, Any]]] = {}

    for region in regions:
        prof = _regional_climate_profile(region.bioclimatic_zone, region.centroid_lat)
        daily_precips: list[float] = []
        soil_moisture = prof["sm_base"]
        states: list[dict[str, Any]] = []

        for d_offset in range(days_weather, -1, -1):
            obs_dt = now - timedelta(days=d_offset)
            doy = obs_dt.timetuple().tm_yday
            # Peak heat around late July / early August (doy ~212)
            season_wave = math.sin(2.0 * math.pi * (doy - 120) / 365.0)
            heatwave_shock = 0.0
            if 170 <= doy <= 265 and rng.random() < 0.08:
                heatwave_shock = float(rng.uniform(3.5, 8.0))  # Sirocco / Chergui hot dry wind episode

            temp_c = round(
                prof["t_mean"] + prof["t_amp"] * season_wave + heatwave_shock + float(rng.normal(0, 1.8)),
                2,
            )
            rh = float(
                np.clip(
                    prof["rh_base"] - 16.0 * season_wave - heatwave_shock * 2.4 + float(rng.normal(0, 6.5)),
                    8.0,
                    96.0,
                )
            )
            rh = round(rh, 2)
            dew_c = round(temp_c - ((100.0 - rh) / 5.0), 2)

            wind_speed = round(max(0.4, prof["wind_base"] + (1.8 if heatwave_shock > 0 else 0.0) + float(rng.normal(0, 1.5))), 2)
            # Summer sirocco tends from S/SW (160-240), winter NW (290-340)
            base_dir = 210.0 if season_wave > 0.2 else 305.0
            wind_dir = round((base_dir + float(rng.normal(0, 35.0))) % 360.0, 1)

            rain_prob = prof["rain_prob"] * (0.15 if 150 <= doy <= 250 else 1.35)
            precip_mm = round(float(rng.exponential(6.5)) if rng.random() < rain_prob else 0.0, 2)
            daily_precips.append(precip_mm)
            precip_7d = round(sum(daily_precips[-7:]), 2)
            precip_30d = round(sum(daily_precips[-30:]), 2)

            # Soil moisture balance
            evap = max(0.002, (temp_c / 35.0) * (1.0 - rh / 110.0) * 0.015)
            soil_moisture = float(np.clip(soil_moisture + precip_mm * 0.008 - evap, 0.03, 0.45))

            # NDVI seasonal vegetation curve modulated by forest cover & moisture
            veg_base = 0.12 + (region.forest_cover_pct / 100.0) * 0.85
            veg_season = 0.08 * math.sin(2.0 * math.pi * (doy - 30) / 365.0)
            ndvi = round(float(np.clip(veg_base + veg_season + (soil_moisture - 0.15) * 0.25 + float(rng.normal(0, 0.015)), 0.08, 0.82)), 3)

            vpd = compute_vpd_kpa(temp_c, rh)
            drought_index = round(
                float(np.clip((vpd * 12.5) + (1.0 - soil_moisture / 0.45) * 42.0 + max(0.0, 30.0 - precip_30d) * 0.45, 2.0, 99.0)),
                2,
            )

            row = {
                "region_id": region.id,
                "grid_lat": round(region.centroid_lat, 3),
                "grid_lon": round(region.centroid_lon, 3),
                "observed_at": obs_dt,
                "temperature_c": temp_c,
                "dewpoint_c": dew_c,
                "relative_humidity_pct": rh,
                "wind_speed_ms": wind_speed,
                "wind_direction_deg": wind_dir,
                "precipitation_mm": precip_mm,
                "precip_7d_mm": precip_7d,
                "precip_30d_mm": precip_30d,
                "soil_moisture_m3m3": round(soil_moisture, 4),
                "ndvi": ndvi,
                "vpd_kpa": vpd,
                "drought_index": drought_index,
                "source_name": "demo_simulator",
                "data_origin": "simulated_demonstration",
            }
            weather_rows.append(row)
            states.append(row)

            # Generate coupled fire thermal anomalies in the 365-day window
            # Fuel availability (forest_cover_pct > 2) + hot/dry/windy conditions
            fuel_factor = min(1.0, (region.forest_cover_pct + 2.0) / 30.0)
            logit = (
                -5.6
                + 0.11 * max(0.0, temp_c - 24.0)
                + 0.055 * max(0.0, 45.0 - rh)
                + 0.14 * max(0.0, wind_speed - 3.5)
                + 1.65 * fuel_factor
                - 3.8 * soil_moisture
                - 0.03 * min(precip_7d, 30.0)
            )
            p_fire = 1.0 / (1.0 + math.exp(-logit))
            if rng.random() < p_fire:
                n_pixels = int(rng.integers(1, 4 if region.forest_cover_pct > 15 else 2))
                for p_i in range(n_pixels):
                    lat_j = round(region.centroid_lat + float(rng.normal(0, 0.11)), 5)
                    lon_j = round(region.centroid_lon + float(rng.normal(0, 0.11)), 5)
                    hr = int(rng.choice([1, 2, 12, 13, 14, 15, 21]))
                    mn = int(rng.integers(0, 60))
                    f_dt = obs_dt.replace(hour=hr, minute=mn)
                    frp = round(float(rng.uniform(4.5, 48.0 if region.forest_cover_pct > 15 else 18.0)), 2)
                    conf_num = float(rng.choice([65.0, 82.0, 91.0]))
                    conf_lbl = "high" if conf_num >= 75 else "nominal"
                    daynight = "D" if 6 <= hr <= 19 else "N"
                    obs_type, filter_flag = classify_thermal_anomaly(lat_j, lon_j, conf_num, frp, daynight)
                    ext_id = hashlib.sha256(
                        f"sim|{region.code}|{f_dt.isoformat()}|{p_i}|{lat_j}|{lon_j}".encode()
                    ).hexdigest()[:32]
                    fire_rows.append(
                        {
                            "external_id": ext_id,
                            "region_id": region.id,
                            "latitude": lat_j,
                            "longitude": lon_j,
                            "acq_date": f_dt.strftime("%Y-%m-%d"),
                            "acq_time": f_dt.strftime("%H%M"),
                            "acq_datetime": f_dt,
                            "satellite": "N" if p_i % 2 == 0 else "N20",
                            "instrument": "VIIRS",
                            "confidence": conf_lbl,
                            "confidence_numeric": conf_num,
                            "brightness": round(315.0 + frp * 0.9, 2),
                            "bright_t31": round(296.0 + float(rng.uniform(0, 8)), 2),
                            "frp": frp,
                            "scan": 0.4,
                            "track": 0.4,
                            "daynight": daynight,
                            "observation_type": obs_type,
                            "is_confirmed_incident": False,
                            "thermal_filter_flag": filter_flag,
                            "data_origin": "simulated_demonstration",
                        }
                    )
        region_daily_states[region.id] = states

    # Also add multi-year historical seasonal archive (2022 - 2025) for richer Historical Analytics
    forest_regions = [r for r in regions if r.forest_cover_pct >= 8.0]
    for year in [2022, 2023, 2024]:
        for region in forest_regions:
            n_events = int(rng.integers(2, 8 if region.forest_cover_pct > 18 else 5))
            for idx in range(n_events):
                # Mediterranean fire season weighting (June - October)
                month = int(rng.choice([5, 6, 7, 7, 8, 8, 8, 9, 9, 10]))
                day = int(rng.integers(1, 28))
                hr = int(rng.integers(10, 18))
                f_dt = datetime(year, month, day, hr, int(rng.integers(0, 59)), tzinfo=timezone.utc)
                if f_dt > now:
                    continue
                lat_j = round(region.centroid_lat + float(rng.normal(0, 0.12)), 5)
                lon_j = round(region.centroid_lon + float(rng.normal(0, 0.12)), 5)
                frp = round(float(rng.uniform(6.0, 55.0)), 2)
                conf_num = float(rng.choice([65.0, 85.0, 92.0]))
                conf_lbl = "high" if conf_num >= 75 else "nominal"
                ext_id = hashlib.sha256(
                    f"hist-sim|{year}|{region.code}|{idx}|{lat_j}|{lon_j}".encode()
                ).hexdigest()[:32]
                fire_rows.append(
                    {
                        "external_id": ext_id,
                        "region_id": region.id,
                        "latitude": lat_j,
                        "longitude": lon_j,
                        "acq_date": f_dt.strftime("%Y-%m-%d"),
                        "acq_time": f_dt.strftime("%H%M"),
                        "acq_datetime": f_dt,
                        "satellite": "Aqua" if year < 2023 else "N",
                        "instrument": "MODIS" if year < 2023 else "VIIRS",
                        "confidence": conf_lbl,
                        "confidence_numeric": conf_num,
                        "brightness": round(320.0 + frp * 0.8, 2),
                        "bright_t31": 298.5,
                        "frp": frp,
                        "scan": 0.5,
                        "track": 0.5,
                        "daynight": "D",
                        "observation_type": "historical_fire_record",
                        "is_confirmed_incident": False,
                        "thermal_filter_flag": "valid_candidate",
                        "data_origin": "simulated_demonstration",
                    }
                )

    # Add a few persistent industrial flare thermal anomalies (filtered out by ML & marked clearly!)
    for idx, site in enumerate(KNOWN_INDUSTRIAL_THERMAL_SITES[:3]):
        f_dt = now - timedelta(days=idx + 1, hours=3)
        lat_j = round(site["lat"] + 0.004, 5)
        lon_j = round(site["lon"] - 0.003, 5)
        obs_type, filter_flag = classify_thermal_anomaly(lat_j, lon_j, 85.0, 14.2, "N")
        ext_id = hashlib.sha256(f"flare-sim|{site['name']}|{f_dt.isoformat()}".encode()).hexdigest()[:32]
        # Find nearest region
        nearest = min(
            regions,
            key=lambda r: (r.centroid_lat - lat_j) ** 2 + (r.centroid_lon - lon_j) ** 2,
        )
        fire_rows.append(
            {
                "external_id": ext_id,
                "region_id": nearest.id,
                "latitude": lat_j,
                "longitude": lon_j,
                "acq_date": f_dt.strftime("%Y-%m-%d"),
                "acq_time": f_dt.strftime("%H%M"),
                "acq_datetime": f_dt,
                "satellite": "N",
                "instrument": "VIIRS",
                "confidence": "high",
                "confidence_numeric": 85.0,
                "brightness": 334.0,
                "bright_t31": 299.1,
                "frp": 14.2,
                "scan": 0.4,
                "track": 0.4,
                "daynight": "N",
                "observation_type": obs_type,
                "is_confirmed_incident": False,
                "thermal_filter_flag": filter_flag,
                "data_origin": "simulated_demonstration",
            }
        )

    return weather_rows, fire_rows
