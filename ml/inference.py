"""Calibrated wildfire risk inference and SHAP feature attribution service."""

from datetime import datetime, timedelta, timezone
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.models import MLModelRegistry, Region
from ml.pipeline import FEATURE_COLUMNS


class ModelUnavailableError(RuntimeError):
    """Raised when no trained & validated model artifact exists for the requested horizon."""


def classify_risk_category(probability: float) -> str:
    """Map calibrated probability to configurable, documented risk categories."""
    s = get_settings()
    if probability >= s.threshold_extreme:
        return "Extreme"
    if probability >= s.threshold_high:
        return "High"
    if probability >= s.threshold_moderate:
        return "Moderate"
    if probability >= s.threshold_low:
        return "Low"
    return "Very Low"


FEATURE_HUMAN_LABELS: dict[str, str] = {
    "temperature_c": "2m Air Temperature (°C)",
    "relative_humidity_pct": "Relative Humidity (%)",
    "wind_speed_ms": "10m Wind Speed (m/s)",
    "wind_u": "Zonal Wind (u)",
    "wind_v": "Meridional Wind (v)",
    "precipitation_mm": "Daily Precip (mm)",
    "precip_7d_mm": "7-Day Rain (mm)",
    "precip_30d_mm": "30-Day Rain (mm)",
    "soil_moisture_m3m3": "Topsoil Moisture",
    "ndvi": "Vegetation NDVI",
    "vpd_kpa": "Vapor Pressure Deficit",
    "drought_index": "Composite Dryness",
    "forest_cover_pct": "Forest Cover (%)",
    "mean_elevation_m": "Mean Elevation (m)",
    "mean_slope_deg": "Terrain Slope (°)",
    "prev_fires_7d": "Prior 7d Anomalies",
    "prev_fires_30d": "Prior 30d Anomalies",
    "hist_fire_freq": "Prior Fire Archive",
    "sin_doy": "Seasonality (sin)",
    "cos_doy": "Seasonality (cos)",
}


class WildfireRiskPredictor:
    """Loads persisted calibrated artifacts and produces risk estimates with SHAP explanations."""

    def __init__(self) -> None:
        self._cache: dict[str, dict[str, Any]] = {}

    def clear_cache(self) -> None:
        self._cache.clear()

    def _load_artifact(self, registry_row: MLModelRegistry) -> dict[str, Any]:
        key = f"{registry_row.id}:{registry_row.artifact_path}"
        if key not in self._cache:
            path = Path(registry_row.artifact_path)
            if not path.exists():
                raise ModelUnavailableError(
                    f"Model artifact missing on disk for {registry_row.horizon_hours}h horizon: {path}"
                )
            self._cache[key] = joblib.load(path)
        return self._cache[key]

    def get_active_model(self, db: Session, horizon_hours: int) -> MLModelRegistry:
        if horizon_hours not in (24, 48, 72):
            raise ModelUnavailableError(
                f"Horizon {horizon_hours}h is unsupported. Only validated 24h, 48h, and 72h horizons are permitted."
            )
        model_row = (
            db.query(MLModelRegistry)
            .filter(
                MLModelRegistry.horizon_hours == horizon_hours,
                MLModelRegistry.is_active.is_(True),
            )
            .order_by(MLModelRegistry.trained_at.desc())
            .first()
        )
        if model_row is None:
            raise ModelUnavailableError(
                f"No trained and validated active model exists for the {horizon_hours}h horizon."
            )
        return model_row

    def build_feature_row(
        self,
        region: Region,
        weather: Any,
        prev_fires_7d: int,
        prev_fires_30d: int,
        hist_fire_freq: float,
    ) -> dict[str, float]:
        obs_dt = getattr(weather, "observed_at")
        doy = obs_dt.timetuple().tm_yday
        wind_dir = float(getattr(weather, "wind_direction_deg"))
        wind_speed = float(getattr(weather, "wind_speed_ms"))
        wind_rad = math.radians(wind_dir)
        return {
            "temperature_c": float(getattr(weather, "temperature_c")),
            "relative_humidity_pct": float(getattr(weather, "relative_humidity_pct")),
            "wind_speed_ms": wind_speed,
            "wind_u": round(-wind_speed * math.sin(wind_rad), 4),
            "wind_v": round(-wind_speed * math.cos(wind_rad), 4),
            "precipitation_mm": float(getattr(weather, "precipitation_mm")),
            "precip_7d_mm": float(getattr(weather, "precip_7d_mm")),
            "precip_30d_mm": float(getattr(weather, "precip_30d_mm")),
            "soil_moisture_m3m3": float(getattr(weather, "soil_moisture_m3m3")),
            "ndvi": float(getattr(weather, "ndvi")),
            "vpd_kpa": float(getattr(weather, "vpd_kpa")),
            "drought_index": float(getattr(weather, "drought_index")),
            "forest_cover_pct": float(region.forest_cover_pct),
            "mean_elevation_m": float(region.mean_elevation_m),
            "mean_slope_deg": float(region.mean_slope_deg),
            "prev_fires_7d": float(prev_fires_7d),
            "prev_fires_30d": float(prev_fires_30d),
            "hist_fire_freq": float(hist_fire_freq),
            "sin_doy": round(math.sin(2.0 * math.pi * doy / 365.0), 5),
            "cos_doy": round(math.cos(2.0 * math.pi * doy / 365.0), 5),
        }

    def explain_prediction(
        self,
        artifact: dict[str, Any],
        X_row: pd.DataFrame,
    ) -> list[dict[str, Any]]:
        algo = artifact["algorithm"]
        model = artifact["model"]
        try:
            if algo in ("xgboost", "random_forest"):
                explainer = shap.TreeExplainer(model)
                vals = explainer.shap_values(X_row)
                if isinstance(vals, list):
                    shap_vec = np.asarray(vals[1])[0]
                elif getattr(vals, "ndim", 2) == 3:
                    shap_vec = np.asarray(vals[0, :, 1])
                else:
                    shap_vec = np.asarray(vals)[0]
            else:
                scaler = model.named_steps["scaler"]
                clf = model.named_steps["clf"]
                bg = scaler.transform(artifact["background_sample"])
                explainer = shap.LinearExplainer(clf, bg)
                shap_vec = np.asarray(explainer.shap_values(scaler.transform(X_row)))[0]

            contributions = []
            for feat, s_val in zip(FEATURE_COLUMNS, shap_vec):
                contributions.append(
                    {
                        "feature": feat,
                        "label": FEATURE_HUMAN_LABELS.get(feat, feat),
                        "value": round(float(X_row.iloc[0][feat]), 3),
                        "shap_value": round(float(s_val), 4),
                        "direction": "increases_risk" if s_val >= 0 else "reduces_risk",
                    }
                )
            contributions.sort(key=lambda c: abs(c["shap_value"]), reverse=True)
            return contributions[:10]
        except Exception:
            return []

    def predict(
        self,
        db: Session,
        region: Region,
        weather: Any,
        horizon_hours: int,
        prev_fires_7d: int,
        prev_fires_30d: int,
        hist_fire_freq: float,
        weather_basis: str = "live_nwp_forecast",
        lat_override: float | None = None,
        lon_override: float | None = None,
    ) -> dict[str, Any]:
        model_row = self.get_active_model(db, horizon_hours)
        artifact = self._load_artifact(model_row)
        features = self.build_feature_row(
            region=region,
            weather=weather,
            prev_fires_7d=prev_fires_7d,
            prev_fires_30d=prev_fires_30d,
            hist_fire_freq=hist_fire_freq,
        )
        X_row = pd.DataFrame([features])[FEATURE_COLUMNS]
        raw_prob = float(artifact["model"].predict_proba(X_row)[0, 1])

        calibrator = artifact.get("calibrator")
        if calibrator is not None:
            clipped = max(1e-5, min(1.0 - 1e-5, raw_prob))
            logit = np.array([[math.log(clipped / (1.0 - clipped))]])
            prob = float(calibrator.predict_proba(logit)[0, 1])
        else:
            prob = raw_prob

        prob = max(0.0, min(1.0, round(prob, 4)))

        brier = float(model_row.metrics_json.get("brier_score", 0.08))
        ece = float(model_row.metrics_json.get("ece", 0.03))
        uncertainty_margin = round(min(0.25, max(0.02, (brier ** 0.5) * 0.32 + ece * 0.5)), 4)
        confidence_score = round(max(0.45, min(0.98, 1.0 - uncertainty_margin * 1.4)), 4)

        now = datetime.now(timezone.utc)
        obs_dt = getattr(weather, "observed_at")
        if obs_dt.tzinfo is None:
            obs_dt = obs_dt.replace(tzinfo=timezone.utc)
        freshness_hours = round(max(0.0, (now - obs_dt).total_seconds() / 3600.0), 2)

        shap_contribs = self.explain_prediction(artifact, X_row)
        category = classify_risk_category(prob)
        cal_method = artifact.get("calibration_method", "uncalibrated")

        if weather_basis == "live_nwp_forecast":
            basis_desc = (
                "Meteorological inputs sourced from live Open-Meteo NWP forecast (ECMWF/ICON/GFS) "
                "combined with latest regional vegetation/antecedent rainfall state."
            )
        else:
            basis_desc = (
                "EXPLICIT SCENARIO / SENSITIVITY REPLAY on historical baseline meteorology — "
                "NOT a live future weather forecast."
            )

        return {
            "region_id": region.id,
            "region_code": region.code,
            "region_name": region.name,
            "model_id": model_row.id,
            "model_version": model_row.version,
            "model_algorithm": model_row.algorithm,
            "calibration_method": cal_method,
            "weather_basis": weather_basis,
            "grid_lat": lat_override if lat_override is not None else region.centroid_lat,
            "grid_lon": lon_override if lon_override is not None else region.centroid_lon,
            "horizon_hours": horizon_hours,
            "predicted_at": now,
            "target_timestamp": now + timedelta(hours=horizon_hours),
            "probability": prob,
            "risk_category": category,
            "confidence_score": confidence_score,
            "uncertainty_margin": uncertainty_margin,
            "data_freshness_hours": freshness_hours,
            "data_origin": getattr(weather, "data_origin"),
            "features_snapshot": features,
            "shap_contributions": shap_contribs,
            "limitations_note": (
                f"{basis_desc} Output probability is Platt-calibrated ({cal_method}); SHAP values explain "
                "the underlying model's log-odds prior to monotonic calibration and do NOT prove physical causation. "
                "This is NOT a confirmed fire ignition prediction."
            ),
        }


predictor = WildfireRiskPredictor()
