"""Health, Command Center operational overview, and audit log endpoints."""

from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.security import require_role
from backend.app.services.forecast_client import forecast_client
from backend.app.db.models import (
    Alert,
    AuditLog,
    DataSource,
    FireObservation,
    IngestionRun,
    MLModelRegistry,
    Region,
    RiskPrediction,
    User,
    WeatherObservation,
)
from backend.app.db.session import get_db

router = APIRouter(tags=["Command Center & Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "healthy" if db_ok else "degraded",
        "service": "PYRION Geospatial Wildfire Intelligence API",
        "version": "1.0.0",
        "database_connected": db_ok,
        "database_backend": "postgresql_postgis" if settings.is_postgres else "sqlite_local",
        "firms_api_configured": settings.firms_configured,
        "cds_api_configured": settings.cds_configured,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/dashboard/overview")
def get_command_center_overview(
    horizon_hours: int = Query(default=24, ge=24, le=72),
    region_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(days=14)

    fire_q = db.query(FireObservation).filter(
        FireObservation.observation_type != "filtered_non_wildfire_thermal"
    )
    if region_id is not None:
        fire_q = fire_q.filter(FireObservation.region_id == region_id)

    total_fire_obs = fire_q.count()
    recent_fire_obs = fire_q.filter(FireObservation.acq_datetime >= recent_cutoff).count()
    confirmed_incidents = fire_q.filter(FireObservation.is_confirmed_incident.is_(True)).count()

    filtered_non_wildfire = (
        db.query(FireObservation)
        .filter(FireObservation.observation_type == "filtered_non_wildfire_thermal")
        .count()
    )

    # Latest live NWP forecast predictions per region for requested horizon
    subq = (
        db.query(
            RiskPrediction.region_id,
            func.max(RiskPrediction.predicted_at).label("max_dt"),
        )
        .filter(
            RiskPrediction.horizon_hours == horizon_hours,
            RiskPrediction.data_origin == "real_forecast",
        )
        .group_by(RiskPrediction.region_id)
        .subquery()
    )
    latest_preds = (
        db.query(RiskPrediction, Region)
        .join(
            subq,
            (RiskPrediction.region_id == subq.c.region_id)
            & (RiskPrediction.predicted_at == subq.c.max_dt),
        )
        .join(Region, RiskPrediction.region_id == Region.id)
        .filter(
            RiskPrediction.horizon_hours == horizon_hours,
            RiskPrediction.data_origin == "real_forecast",
        )
        .all()
    )

    if not latest_preds and settings.enable_live_forecast and settings.pyrion_env != "test":
        try:
            from backend.app.api.v1.predictions import list_latest_predictions

            list_latest_predictions(horizon_hours=horizon_hours, refresh=False, db=db)
            latest_preds = (
                db.query(RiskPrediction, Region)
                .join(
                    subq,
                    (RiskPrediction.region_id == subq.c.region_id)
                    & (RiskPrediction.predicted_at == subq.c.max_dt),
                )
                .join(Region, RiskPrediction.region_id == Region.id)
                .filter(
                    RiskPrediction.horizon_hours == horizon_hours,
                    RiskPrediction.data_origin == "real_forecast",
                )
                .all()
            )
        except Exception:
            latest_preds = []

    high_risk_zones = []
    for pred, reg in latest_preds:
        if pred.risk_category in ("High", "Extreme"):
            high_risk_zones.append(
                {
                    "region_id": reg.id,
                    "code": reg.code,
                    "name": reg.name,
                    "bioclimatic_zone": reg.bioclimatic_zone,
                    "probability": pred.probability,
                    "risk_category": pred.risk_category,
                    "predicted_at": pred.predicted_at.isoformat(),
                    "data_origin": pred.data_origin,
                }
            )
    high_risk_zones.sort(key=lambda x: x["probability"], reverse=True)

    # Latest regional weather summary
    w_q = db.query(WeatherObservation)
    if region_id is not None:
        w_q = w_q.filter(WeatherObservation.region_id == region_id)
    latest_w_obs = w_q.order_by(WeatherObservation.observed_at.desc()).limit(24).all()

    env_summary = {
        "mean_temperature_c": round(sum(w.temperature_c for w in latest_w_obs) / len(latest_w_obs), 1)
        if latest_w_obs
        else None,
        "mean_relative_humidity_pct": round(
            sum(w.relative_humidity_pct for w in latest_w_obs) / len(latest_w_obs), 1
        )
        if latest_w_obs
        else None,
        "mean_wind_speed_ms": round(sum(w.wind_speed_ms for w in latest_w_obs) / len(latest_w_obs), 1)
        if latest_w_obs
        else None,
        "mean_soil_moisture": round(
            sum(w.soil_moisture_m3m3 for w in latest_w_obs) / len(latest_w_obs), 3
        )
        if latest_w_obs
        else None,
        "mean_ndvi": round(sum(w.ndvi for w in latest_w_obs) / len(latest_w_obs), 3)
        if latest_w_obs
        else None,
        "latest_observed_at": latest_w_obs[0].observed_at.isoformat() if latest_w_obs else None,
    }

    active_models = (
        db.query(MLModelRegistry)
        .filter(MLModelRegistry.is_active.is_(True))
        .order_by(MLModelRegistry.horizon_hours)
        .all()
    )
    active_alerts_count = db.query(Alert).filter(Alert.status == "active").count()

    sources = db.query(DataSource).all()
    last_ingestion = (
        db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).first()
    )

    origins_in_db = [
        row[0] for row in db.query(FireObservation.data_origin).distinct().all()
    ]
    is_demo_only = origins_in_db == ["simulated_demonstration"] or not origins_in_db

    # Historical monthly summary (last 12 months / archive)
    recent_fires_list = (
        fire_q.order_by(FireObservation.acq_datetime.desc()).limit(250).all()
    )
    monthly_counts: dict[str, int] = {}
    for f in recent_fires_list:
        ym = f.acq_date[:7]
        monthly_counts[ym] = monthly_counts.get(ym, 0) + 1
    monthly_series = [
        {"month": k, "observations": v} for k, v in sorted(monthly_counts.items())[-12:]
    ]

    return {
        "generated_at": now.isoformat(),
        "data_mode": "simulated_demonstration" if is_demo_only else "mixed_or_real_observations",
        "data_origins": origins_in_db,
        "forecast_available": len(latest_preds) > 0,
        "forecast_status": forecast_client.status_summary(),
        "kpis": {
            "active_thermal_anomalies_14d": recent_fire_obs,
            "confirmed_wildfire_incidents": confirmed_incidents,
            "total_historical_observations": total_fire_obs,
            "filtered_non_wildfire_anomalies": filtered_non_wildfire,
            "high_risk_regions_count": len(high_risk_zones),
            "active_alerts_count": active_alerts_count,
            "monitored_regions_count": db.query(Region).count(),
        },
        "high_risk_zones": high_risk_zones,
        "all_region_risks": [
            {
                "region_id": r.id,
                "code": r.code,
                "name": r.name,
                "probability": p.probability,
                "risk_category": p.risk_category,
                "predicted_at": p.predicted_at.isoformat(),
                "data_freshness_hours": p.data_freshness_hours,
                "data_origin": p.data_origin,
            }
            for p, r in sorted(latest_preds, key=lambda pair: pair[0].probability, reverse=True)
        ],
        "environmental_conditions": env_summary,
        "monthly_activity": monthly_series,
        "models_status": [
            {
                "id": m.id,
                "model_name": m.model_name,
                "algorithm": m.algorithm,
                "version": m.version,
                "horizon_hours": m.horizon_hours,
                "roc_auc": m.metrics_json.get("roc_auc"),
                "pr_auc": m.metrics_json.get("pr_auc"),
                "trained_at": m.trained_at.isoformat(),
            }
            for m in active_models
        ],
        "data_sources_summary": [
            {
                "name": s.name,
                "display_name": s.display_name,
                "status": s.status,
                "last_sync_at": s.last_sync_at.isoformat() if s.last_sync_at else None,
                "records_count": s.records_count,
            }
            for s in sources
        ],
        "last_ingestion": {
            "source_name": last_ingestion.source_name,
            "status": last_ingestion.status,
            "data_origin": last_ingestion.data_origin,
            "records_inserted": last_ingestion.records_inserted,
            "completed_at": last_ingestion.completed_at.isoformat() if last_ingestion.completed_at else None,
        }
        if last_ingestion
        else None,
        "thresholds": {
            "low": settings.threshold_low,
            "moderate": settings.threshold_moderate,
            "high": settings.threshold_high,
            "extreme": settings.threshold_extreme,
        },
    }


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": log.id,
            "actor_email": log.actor_email,
            "action": log.action,
            "resource_type": log.resource_type,
            "resource_id": log.resource_id,
            "details": log.details,
            "ip_address": log.ip_address,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
