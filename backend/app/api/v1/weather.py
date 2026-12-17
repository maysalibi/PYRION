"""Meteorological and environmental intelligence endpoints (ERA5 aligned)."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.app.db.models import Region, WeatherObservation
from backend.app.db.session import get_db

router = APIRouter(prefix="/weather", tags=["Environmental & Meteorological Intelligence"])


@router.get("")
def get_weather_observations(
    region_id: int | None = Query(default=None, ge=1),
    days: int = Query(default=30, ge=1, le=365),
    limit: int = Query(default=500, ge=1, le=3000),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    q = (
        db.query(WeatherObservation, Region.name, Region.code)
        .join(Region, WeatherObservation.region_id == Region.id)
        .filter(WeatherObservation.observed_at >= cutoff)
    )
    if region_id is not None:
        q = q.filter(WeatherObservation.region_id == region_id)

    rows = q.order_by(WeatherObservation.observed_at.desc()).limit(limit).all()
    items = [
        {
            "id": w.id,
            "region_id": w.region_id,
            "region_code": code,
            "region_name": rname,
            "grid_lat": w.grid_lat,
            "grid_lon": w.grid_lon,
            "observed_at": w.observed_at.isoformat(),
            "temperature_c": w.temperature_c,
            "dewpoint_c": w.dewpoint_c,
            "relative_humidity_pct": w.relative_humidity_pct,
            "wind_speed_ms": w.wind_speed_ms,
            "wind_direction_deg": w.wind_direction_deg,
            "precipitation_mm": w.precipitation_mm,
            "precip_7d_mm": w.precip_7d_mm,
            "precip_30d_mm": w.precip_30d_mm,
            "soil_moisture_m3m3": w.soil_moisture_m3m3,
            "ndvi": w.ndvi,
            "vpd_kpa": w.vpd_kpa,
            "drought_index": w.drought_index,
            "source_name": w.source_name,
            "data_origin": w.data_origin,
        }
        for w, rname, code in rows
    ]
    return {"total": len(items), "items": items}


@router.get("/trends")
def get_environmental_trends(
    region_id: int | None = Query(default=None, ge=1),
    days: int = Query(default=90, ge=7, le=365),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    q = db.query(WeatherObservation).filter(WeatherObservation.observed_at >= cutoff)
    if region_id is not None:
        q = q.filter(WeatherObservation.region_id == region_id)
    rows = q.order_by(WeatherObservation.observed_at.asc()).all()

    by_day: dict[str, list[WeatherObservation]] = {}
    for w in rows:
        day_str = w.observed_at.strftime("%Y-%m-%d")
        by_day.setdefault(day_str, []).append(w)

    series = []
    for day_str, group in sorted(by_day.items()):
        n = len(group)
        series.append(
            {
                "date": day_str,
                "temperature_c": round(sum(x.temperature_c for x in group) / n, 2),
                "relative_humidity_pct": round(sum(x.relative_humidity_pct for x in group) / n, 2),
                "wind_speed_ms": round(sum(x.wind_speed_ms for x in group) / n, 2),
                "precipitation_mm": round(sum(x.precipitation_mm for x in group) / n, 2),
                "soil_moisture_m3m3": round(sum(x.soil_moisture_m3m3 for x in group) / n, 4),
                "ndvi": round(sum(x.ndvi for x in group) / n, 3),
                "vpd_kpa": round(sum(x.vpd_kpa for x in group) / n, 3),
                "drought_index": round(sum(x.drought_index for x in group) / n, 2),
                "data_origin": group[0].data_origin,
            }
        )

    return {
        "region_id": region_id,
        "days": days,
        "series": series,
    }
