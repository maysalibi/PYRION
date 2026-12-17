"""Historical wildfire analytics and meteorological correlation endpoints."""

from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.db.models import FireObservation, Region, WeatherObservation
from backend.app.db.session import get_db

router = APIRouter(prefix="/analytics", tags=["Historical Analytics"])


@router.get("")
def get_historical_analytics(
    region_id: int | None = Query(default=None, ge=1),
    year: int | None = Query(default=None, ge=2000, le=2035),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    fire_q = (
        db.query(FireObservation, Region)
        .join(Region, FireObservation.region_id == Region.id)
        .filter(FireObservation.observation_type != "filtered_non_wildfire_thermal")
    )
    if region_id is not None:
        fire_q = fire_q.filter(FireObservation.region_id == region_id)
    if year is not None:
        fire_q = fire_q.filter(FireObservation.acq_date.like(f"{year}-%"))

    fire_rows = fire_q.all()

    # Monthly seasonality (1..12)
    month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    seasonal_map = {m: {"month": month_names[m - 1], "month_num": m, "observations": 0, "avg_frp": 0.0, "_frps": []} for m in range(1, 13)}
    yearly_map: dict[int, int] = {}
    region_map: dict[str, dict[str, Any]] = {}

    for f, reg in fire_rows:
        m_num = f.acq_datetime.month
        y_num = f.acq_datetime.year
        seasonal_map[m_num]["observations"] += 1
        seasonal_map[m_num]["_frps"].append(f.frp)
        yearly_map[y_num] = yearly_map.get(y_num, 0) + 1

        if reg.code not in region_map:
            region_map[reg.code] = {
                "region_id": reg.id,
                "code": reg.code,
                "name": reg.name,
                "bioclimatic_zone": reg.bioclimatic_zone,
                "forest_cover_pct": reg.forest_cover_pct,
                "observations": 0,
                "total_frp": 0.0,
            }
        region_map[reg.code]["observations"] += 1
        region_map[reg.code]["total_frp"] = round(region_map[reg.code]["total_frp"] + f.frp, 1)

    seasonal = []
    for m in range(1, 13):
        item = seasonal_map[m]
        frps = item.pop("_frps")
        item["avg_frp"] = round(sum(frps) / len(frps), 2) if frps else 0.0
        seasonal.append(item)

    yearly = [{"year": y, "observations": c} for y, c in sorted(yearly_map.items())]
    hotspots = sorted(region_map.values(), key=lambda x: x["observations"], reverse=True)

    # Compute genuine Pearson correlations between regional fire count and weather averages
    w_q = db.query(WeatherObservation)
    if region_id is not None:
        w_q = w_q.filter(WeatherObservation.region_id == region_id)
    w_rows = w_q.all()

    # Daily paired fire counts vs weather averages
    weather_by_day_reg: dict[tuple[int, str], WeatherObservation] = {}
    for w in w_rows:
        weather_by_day_reg[(w.region_id, w.observed_at.strftime("%Y-%m-%d"))] = w

    fire_counts_by_day_reg: dict[tuple[int, str], int] = {}
    for f, _ in fire_rows:
        k = (f.region_id or 0, f.acq_date)
        fire_counts_by_day_reg[k] = fire_counts_by_day_reg.get(k, 0) + 1

    paired_features: dict[str, list[float]] = {
        "temperature_c": [],
        "relative_humidity_pct": [],
        "wind_speed_ms": [],
        "soil_moisture_m3m3": [],
        "vpd_kpa": [],
        "drought_index": [],
        "fire_occurred": [],
    }
    for key, w in weather_by_day_reg.items():
        paired_features["temperature_c"].append(w.temperature_c)
        paired_features["relative_humidity_pct"].append(w.relative_humidity_pct)
        paired_features["wind_speed_ms"].append(w.wind_speed_ms)
        paired_features["soil_moisture_m3m3"].append(w.soil_moisture_m3m3)
        paired_features["vpd_kpa"].append(w.vpd_kpa)
        paired_features["drought_index"].append(w.drought_index)
        paired_features["fire_occurred"].append(1.0 if fire_counts_by_day_reg.get(key, 0) > 0 else 0.0)

    correlations = []
    y_arr = np.asarray(paired_features["fire_occurred"])
    if len(y_arr) > 10 and np.std(y_arr) > 0:
        for feat, label in [
            ("temperature_c", "2m Temperature (°C)"),
            ("vpd_kpa", "Vapor Pressure Deficit (kPa)"),
            ("drought_index", "Dryness Index"),
            ("wind_speed_ms", "10m Wind Speed (m/s)"),
            ("relative_humidity_pct", "Relative Humidity (%)"),
            ("soil_moisture_m3m3", "Soil Moisture (m³/m³)"),
        ]:
            x_arr = np.asarray(paired_features[feat])
            if np.std(x_arr) > 0:
                corr = float(np.corrcoef(x_arr, y_arr)[0, 1])
            else:
                corr = 0.0
            correlations.append(
                {
                    "feature": feat,
                    "label": label,
                    "pearson_r": round(corr, 4),
                    "sample_size": len(y_arr),
                }
            )

    origins = sorted({f.data_origin for f, _ in fire_rows})

    return {
        "total_observations": len(fire_rows),
        "data_origins": origins,
        "seasonal_pattern": seasonal,
        "yearly_comparison": yearly,
        "regional_hotspots": hotspots,
        "meteorological_correlations": correlations,
    }
