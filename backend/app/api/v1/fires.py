"""Live & historical NASA FIRMS fire/thermal anomaly endpoints."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from backend.app.core.security import record_audit_log, require_role
from backend.app.db.models import FireObservation, Region, User
from backend.app.db.session import get_db

router = APIRouter(prefix="/fires", tags=["Fire & Thermal Anomaly Monitoring"])


def _serialize_fire(f: FireObservation, region_name: str | None) -> dict[str, Any]:
    return {
        "id": f.id,
        "external_id": f.external_id,
        "region_id": f.region_id,
        "region_name": region_name,
        "latitude": f.latitude,
        "longitude": f.longitude,
        "acq_date": f.acq_date,
        "acq_time": f.acq_time,
        "acq_datetime": f.acq_datetime.isoformat(),
        "satellite": f.satellite,
        "instrument": f.instrument,
        "confidence": f.confidence,
        "confidence_numeric": f.confidence_numeric,
        "brightness": f.brightness,
        "bright_t31": f.bright_t31,
        "frp": f.frp,
        "daynight": f.daynight,
        "observation_type": f.observation_type,
        "is_confirmed_incident": f.is_confirmed_incident,
        "thermal_filter_flag": f.thermal_filter_flag,
        "data_origin": f.data_origin,
        "classification_note": (
            "Confirmed wildfire incident (operator verified)."
            if f.is_confirmed_incident
            else "Unconfirmed satellite thermal anomaly observation — NOT automatically a confirmed wildfire."
        ),
    }


@router.get("")
def list_active_fires(
    days: int = Query(default=30, ge=1, le=365),
    region_id: int | None = Query(default=None, ge=1),
    min_confidence: float = Query(default=0.0, ge=0.0, le=100.0),
    include_filtered: bool = Query(default=False),
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    q = (
        db.query(FireObservation, Region.name)
        .outerjoin(Region, FireObservation.region_id == Region.id)
        .filter(
            FireObservation.acq_datetime >= cutoff,
            FireObservation.confidence_numeric >= min_confidence,
        )
    )
    if region_id is not None:
        q = q.filter(FireObservation.region_id == region_id)
    if not include_filtered:
        q = q.filter(FireObservation.observation_type != "filtered_non_wildfire_thermal")

    total = q.count()
    rows = q.order_by(FireObservation.acq_datetime.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [_serialize_fire(f, rname) for f, rname in rows],
    }


@router.get("/historical")
def list_historical_fires(
    start_date: str | None = None,
    end_date: str | None = None,
    region_id: int | None = Query(default=None, ge=1),
    min_confidence: float = Query(default=0.0, ge=0.0, le=100.0),
    include_filtered: bool = Query(default=False),
    limit: int = Query(default=300, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = (
        db.query(FireObservation, Region.name)
        .outerjoin(Region, FireObservation.region_id == Region.id)
        .filter(FireObservation.confidence_numeric >= min_confidence)
    )
    if start_date:
        q = q.filter(FireObservation.acq_date >= start_date)
    if end_date:
        q = q.filter(FireObservation.acq_date <= end_date)
    if region_id is not None:
        q = q.filter(FireObservation.region_id == region_id)
    if not include_filtered:
        q = q.filter(FireObservation.observation_type != "filtered_non_wildfire_thermal")

    total = q.count()
    rows = q.order_by(FireObservation.acq_datetime.desc()).offset(offset).limit(limit).all()
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [_serialize_fire(f, rname) for f, rname in rows],
    }


@router.get("/clusters")
def get_fire_clusters(
    days: int = Query(default=90, ge=1, le=1825),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Aggregate spatial fire clusters by 0.15-degree cells for map visualization."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = (
        db.query(FireObservation, Region.name)
        .outerjoin(Region, FireObservation.region_id == Region.id)
        .filter(
            FireObservation.acq_datetime >= cutoff,
            FireObservation.observation_type != "filtered_non_wildfire_thermal",
        )
        .all()
    )
    clusters: dict[tuple[float, float], dict[str, Any]] = {}
    for f, rname in rows:
        key = (round(f.latitude * 6.0) / 6.0, round(f.longitude * 6.0) / 6.0)
        if key not in clusters:
            clusters[key] = {
                "cluster_lat": round(key[0], 3),
                "cluster_lon": round(key[1], 3),
                "region_name": rname or "Tunisia",
                "count": 0,
                "max_frp": 0.0,
                "avg_confidence": 0.0,
                "latest_acq": f.acq_datetime.isoformat(),
                "data_origin": f.data_origin,
            }
        c = clusters[key]
        c["avg_confidence"] = round(
            (c["avg_confidence"] * c["count"] + f.confidence_numeric) / (c["count"] + 1), 1
        )
        c["count"] += 1
        c["max_frp"] = max(c["max_frp"], round(f.frp, 2))
        if f.acq_datetime.isoformat() > c["latest_acq"]:
            c["latest_acq"] = f.acq_datetime.isoformat()

    return sorted(clusters.values(), key=lambda x: x["count"], reverse=True)


@router.post("/{fire_id}/confirm")
def toggle_confirmed_incident(
    fire_id: int,
    confirmed: bool = True,
    request: Request = None,
    user: User = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    obs = db.query(FireObservation).filter(FireObservation.id == fire_id).first()
    if obs is None:
        raise HTTPException(status_code=404, detail="Fire observation not found.")
    obs.is_confirmed_incident = confirmed
    record_audit_log(
        db=db,
        action="confirm_fire_observation",
        resource_type="fire_observation",
        resource_id=str(fire_id),
        details={"confirmed": confirmed},
        user=user,
        request=request,
    )
    db.commit()
    return {"id": obs.id, "is_confirmed_incident": obs.is_confirmed_incident}
