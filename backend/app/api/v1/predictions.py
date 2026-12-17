"""Predictive wildfire risk inference using genuine NWP forecasts or explicit scenario replay."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.db.models import FireObservation, MLModelRegistry, Region, RiskPrediction, WeatherObservation
from backend.app.db.session import get_db
from backend.app.schemas import PredictionRunRequest
from backend.app.services.alert_service import evaluate_prediction_for_alerts
from backend.app.services.era5_client import compute_vpd_kpa
from backend.app.services.forecast_client import ForecastUnavailableError, forecast_client
from ml.inference import ModelUnavailableError, predictor

router = APIRouter(prefix="/predictions", tags=["Predictive Risk Analysis"])


def _serialize_prediction(p: RiskPrediction, region: Region, model: MLModelRegistry | None) -> dict[str, Any]:
    is_scenario = "scenario" in (p.data_origin or "") or "simulated" in (p.data_origin or "")
    return {
        "id": p.id,
        "region_id": p.region_id,
        "region_code": region.code,
        "region_name": region.name,
        "bioclimatic_zone": region.bioclimatic_zone,
        "model_id": p.model_id,
        "model_version": model.version if model else "unknown",
        "model_algorithm": model.algorithm if model else "unknown",
        "calibration_method": (model.metrics_json.get("calibration_method") if model else None) or "platt_sigmoid",
        "weather_basis": "scenario_replay_historical_baseline" if is_scenario else "live_nwp_forecast",
        "grid_lat": p.grid_lat,
        "grid_lon": p.grid_lon,
        "horizon_hours": p.horizon_hours,
        "predicted_at": p.predicted_at.isoformat(),
        "target_timestamp": p.target_timestamp.isoformat(),
        "probability": p.probability,
        "risk_category": p.risk_category,
        "confidence_score": p.confidence_score,
        "uncertainty_margin": p.uncertainty_margin,
        "data_freshness_hours": p.data_freshness_hours,
        "data_origin": p.data_origin,
        "features_snapshot": p.features_snapshot_json,
        "shap_contributions": p.shap_contributions_json,
        "limitations_note": p.limitations_note,
    }


def _fire_history_counts(db: Session, region_id: int, now: datetime) -> tuple[int, int, int]:
    d7 = now - timedelta(days=7)
    d30 = now - timedelta(days=30)
    p7 = (
        db.query(FireObservation)
        .filter(
            FireObservation.region_id == region_id,
            FireObservation.observation_type != "filtered_non_wildfire_thermal",
            FireObservation.acq_datetime >= d7,
        )
        .count()
    )
    p30 = (
        db.query(FireObservation)
        .filter(
            FireObservation.region_id == region_id,
            FireObservation.observation_type != "filtered_non_wildfire_thermal",
            FireObservation.acq_datetime >= d30,
        )
        .count()
    )
    hist = (
        db.query(FireObservation)
        .filter(
            FireObservation.region_id == region_id,
            FireObservation.observation_type != "filtered_non_wildfire_thermal",
        )
        .count()
    )
    return p7, p30, hist


@router.get("/forecast-status")
def get_forecast_provider_status() -> dict[str, Any]:
    return forecast_client.status_summary()


@router.get("")
def list_latest_predictions(
    horizon_hours: int = Query(default=24),
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    if horizon_hours not in (24, 48, 72):
        raise HTTPException(
            status_code=400,
            detail=f"Horizon {horizon_hours}h is not supported. Only validated 24h, 48h, and 72h horizons exist.",
        )

    try:
        predictor.get_active_model(db, horizon_hours)
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    now = datetime.now(timezone.utc)
    recent_cutoff = now - timedelta(hours=2)

    if not refresh:
        subq = (
            db.query(
                RiskPrediction.region_id,
                func.max(RiskPrediction.predicted_at).label("max_dt"),
            )
            .filter(
                RiskPrediction.horizon_hours == horizon_hours,
                RiskPrediction.data_origin == "real_forecast",
                RiskPrediction.predicted_at >= recent_cutoff,
            )
            .group_by(RiskPrediction.region_id)
            .subquery()
        )
        rows = (
            db.query(RiskPrediction, Region, MLModelRegistry)
            .join(
                subq,
                (RiskPrediction.region_id == subq.c.region_id)
                & (RiskPrediction.predicted_at == subq.c.max_dt),
            )
            .join(Region, RiskPrediction.region_id == Region.id)
            .outerjoin(MLModelRegistry, RiskPrediction.model_id == MLModelRegistry.id)
            .filter(RiskPrediction.horizon_hours == horizon_hours)
            .order_by(RiskPrediction.probability.desc())
            .all()
        )
        if rows:
            return [_serialize_prediction(p, r, m) for p, r, m in rows]

    # Live NWP forecast generation across all regions (never substitutes ERA5 historical weather)
    regions = db.query(Region).order_by(Region.code).all()
    antecedent_map: dict[int, WeatherObservation] = {}
    for reg in regions:
        lw = (
            db.query(WeatherObservation)
            .filter(WeatherObservation.region_id == reg.id)
            .order_by(WeatherObservation.observed_at.desc())
            .first()
        )
        if lw is not None:
            antecedent_map[reg.id] = lw

    try:
        forecasts_by_region = forecast_client.fetch_batch_forecasts(
            regions=regions,
            horizon_hours=horizon_hours,
            antecedent_by_region=antecedent_map,
        )
    except ForecastUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    results: list[dict[str, Any]] = []
    for reg in regions:
        fc = forecasts_by_region.get(reg.id)
        if not fc:
            continue
        p7, p30, hist = _fire_history_counts(db, reg.id, now)
        res = predictor.predict(
            db=db,
            region=reg,
            weather=SimpleNamespace(**fc),
            horizon_hours=horizon_hours,
            prev_fires_7d=p7,
            prev_fires_30d=p30,
            hist_fire_freq=float(hist),
            weather_basis="live_nwp_forecast",
        )
        pred_row = RiskPrediction(
            region_id=reg.id,
            model_id=res["model_id"],
            grid_lat=res["grid_lat"],
            grid_lon=res["grid_lon"],
            horizon_hours=res["horizon_hours"],
            predicted_at=res["predicted_at"],
            target_timestamp=res["target_timestamp"],
            probability=res["probability"],
            risk_category=res["risk_category"],
            confidence_score=res["confidence_score"],
            uncertainty_margin=res["uncertainty_margin"],
            data_freshness_hours=res["data_freshness_hours"],
            data_origin=res["data_origin"],
            features_snapshot_json=res["features_snapshot"],
            shap_contributions_json=res["shap_contributions"],
            limitations_note=res["limitations_note"],
        )
        db.add(pred_row)
        db.flush()
        evaluate_prediction_for_alerts(db, pred_row, reg)
        model_obj = db.query(MLModelRegistry).filter(MLModelRegistry.id == pred_row.model_id).first()
        results.append(_serialize_prediction(pred_row, reg, model_obj))

    db.commit()
    results.sort(key=lambda x: x["probability"], reverse=True)
    return results


@router.get("/grid")
def get_risk_map_geojson(
    horizon_hours: int = Query(default=24),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return GeoJSON FeatureCollection of regions enriched with live forecast risk or boundary-only metadata."""
    forecast_available = True
    forecast_error: str | None = None
    by_region: dict[int, dict[str, Any]] = {}

    try:
        latest = list_latest_predictions(horizon_hours=horizon_hours, refresh=False, db=db)
        by_region = {item["region_id"]: item for item in latest}
    except HTTPException as exc:
        if exc.status_code == 503:
            forecast_available = False
            forecast_error = str(exc.detail)
        else:
            raise

    regions = db.query(Region).order_by(Region.code).all()
    features = []
    for reg in regions:
        pred = by_region.get(reg.id)
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "region_id": reg.id,
                    "code": reg.code,
                    "name": reg.name,
                    "name_local": reg.name_local,
                    "bioclimatic_zone": reg.bioclimatic_zone,
                    "forest_cover_pct": reg.forest_cover_pct,
                    "mean_elevation_m": reg.mean_elevation_m,
                    **({"probability": pred["probability"]} if pred else {}),
                    "risk_category": pred["risk_category"] if pred else "Forecast Unavailable",
                    "horizon_hours": horizon_hours,
                    "weather_basis": pred["weather_basis"] if pred else "forecast_unavailable",
                    "data_origin": pred["data_origin"] if pred else "none",
                    "predicted_at": pred["predicted_at"] if pred else None,
                },
                "geometry": reg.geometry_geojson,
            }
        )
    return {
        "type": "FeatureCollection",
        "forecast_available": forecast_available,
        "forecast_error": forecast_error,
        "features": features,
    }


@router.post("/run")
def run_prediction(
    payload: PredictionRunRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    region = db.query(Region).filter(Region.id == payload.region_id).first()
    if region is None:
        raise HTTPException(status_code=404, detail="Selected region not found.")

    latest_w = (
        db.query(WeatherObservation)
        .filter(WeatherObservation.region_id == region.id)
        .order_by(WeatherObservation.observed_at.desc())
        .first()
    )

    if payload.mode == "live_forecast":
        try:
            fc_map = forecast_client.fetch_batch_forecasts(
                regions=[region],
                horizon_hours=payload.horizon_hours,
                antecedent_by_region={region.id: latest_w} if latest_w else {},
            )
            weather_input = SimpleNamespace(**fc_map[region.id])
            weather_basis = "live_nwp_forecast"
        except ForecastUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc))
    else:
        if latest_w is None:
            raise HTTPException(
                status_code=400,
                detail=f"No baseline environmental record available for {region.name} scenario replay.",
            )
        temp_c = payload.temperature_override_c if payload.temperature_override_c is not None else latest_w.temperature_c
        rh_pct = payload.humidity_override_pct if payload.humidity_override_pct is not None else latest_w.relative_humidity_pct
        wind_ms = payload.wind_speed_override_ms if payload.wind_speed_override_ms is not None else latest_w.wind_speed_ms
        weather_input = SimpleNamespace(
            observed_at=latest_w.observed_at,
            temperature_c=temp_c,
            relative_humidity_pct=rh_pct,
            wind_speed_ms=wind_ms,
            wind_direction_deg=latest_w.wind_direction_deg,
            precipitation_mm=latest_w.precipitation_mm,
            precip_7d_mm=latest_w.precip_7d_mm,
            precip_30d_mm=latest_w.precip_30d_mm,
            soil_moisture_m3m3=latest_w.soil_moisture_m3m3,
            ndvi=latest_w.ndvi,
            vpd_kpa=compute_vpd_kpa(temp_c, rh_pct),
            drought_index=latest_w.drought_index,
            data_origin="scenario_replay_on_" + latest_w.data_origin,
        )
        weather_basis = "scenario_replay_historical_baseline"

    now = datetime.now(timezone.utc)
    p7, p30, hist = _fire_history_counts(db, region.id, now)

    try:
        res = predictor.predict(
            db=db,
            region=region,
            weather=weather_input,
            horizon_hours=payload.horizon_hours,
            prev_fires_7d=p7,
            prev_fires_30d=p30,
            hist_fire_freq=float(hist),
            weather_basis=weather_basis,
            lat_override=payload.latitude,
            lon_override=payload.longitude,
        )
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    pred_row = RiskPrediction(
        region_id=region.id,
        model_id=res["model_id"],
        grid_lat=res["grid_lat"],
        grid_lon=res["grid_lon"],
        horizon_hours=res["horizon_hours"],
        predicted_at=res["predicted_at"],
        target_timestamp=res["target_timestamp"],
        probability=res["probability"],
        risk_category=res["risk_category"],
        confidence_score=res["confidence_score"],
        uncertainty_margin=res["uncertainty_margin"],
        data_freshness_hours=res["data_freshness_hours"],
        data_origin=res["data_origin"],
        features_snapshot_json=res["features_snapshot"],
        shap_contributions_json=res["shap_contributions"],
        limitations_note=res["limitations_note"],
    )
    db.add(pred_row)
    db.flush()
    new_alerts = evaluate_prediction_for_alerts(db, pred_row, region) if weather_basis == "live_nwp_forecast" else []
    db.commit()

    model_obj = db.query(MLModelRegistry).filter(MLModelRegistry.id == pred_row.model_id).first()
    out = _serialize_prediction(pred_row, region, model_obj)
    out["triggered_alerts_count"] = len(new_alerts)
    return out


@router.get("/history")
def get_prediction_history(
    region_id: int | None = Query(default=None, ge=1),
    horizon_hours: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    q = (
        db.query(RiskPrediction, Region, MLModelRegistry)
        .join(Region, RiskPrediction.region_id == Region.id)
        .outerjoin(MLModelRegistry, RiskPrediction.model_id == MLModelRegistry.id)
    )
    if region_id is not None:
        q = q.filter(RiskPrediction.region_id == region_id)
    if horizon_hours is not None:
        q = q.filter(RiskPrediction.horizon_hours == horizon_hours)
    rows = q.order_by(RiskPrediction.predicted_at.desc()).limit(limit).all()
    return [_serialize_prediction(p, r, m) for p, r, m in rows]
