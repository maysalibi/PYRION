"""Independent ML training, Platt calibration, ECE evaluation, and SHAP pipeline for PYRION.

Executable directly via:
    python -m ml.train --horizons 24 48 72
"""

import argparse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap
from loguru import logger
from sklearn.calibration import calibration_curve
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session
from xgboost import XGBClassifier

from backend.app.core.config import get_settings
from backend.app.db.models import FireObservation, MLModelRegistry, Region, WeatherObservation
from backend.app.db.session import SessionLocal
from ml.pipeline import FEATURE_COLUMNS, WildfireDataPipeline


def _load_dataframes_from_db(db: Session) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    regions = db.query(Region).all()
    weather = db.query(WeatherObservation).all()
    fires = db.query(FireObservation).all()

    regions_df = pd.DataFrame(
        [
            {
                "id": r.id,
                "code": r.code,
                "name": r.name,
                "bioclimatic_zone": r.bioclimatic_zone,
                "centroid_lat": r.centroid_lat,
                "centroid_lon": r.centroid_lon,
                "forest_cover_pct": r.forest_cover_pct,
                "mean_elevation_m": r.mean_elevation_m,
                "mean_slope_deg": r.mean_slope_deg,
            }
            for r in regions
        ]
    )

    weather_df = pd.DataFrame(
        [
            {
                "region_id": w.region_id,
                "grid_lat": w.grid_lat,
                "grid_lon": w.grid_lon,
                "observed_at": w.observed_at,
                "temperature_c": w.temperature_c,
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
                "data_origin": w.data_origin,
            }
            for w in weather
        ]
    )

    fire_df = pd.DataFrame(
        [
            {
                "region_id": f.region_id,
                "latitude": f.latitude,
                "longitude": f.longitude,
                "acq_datetime": f.acq_datetime,
                "satellite": f.satellite,
                "frp": f.frp,
                "observation_type": f.observation_type,
                "data_origin": f.data_origin,
            }
            for f in fires
        ]
    )
    return weather_df, fire_df, regions_df


def _probs_to_logits(probs: np.ndarray) -> np.ndarray:
    clipped = np.clip(probs, 1e-5, 1.0 - 1e-5)
    return np.log(clipped / (1.0 - clipped)).reshape(-1, 1)


def _fit_platt_calibrator(
    base_model: Any,
    cal_df: pd.DataFrame,
    train_df: pd.DataFrame,
) -> tuple[LogisticRegression | None, str]:
    """Fit post-hoc Platt sigmoid calibration on held-out calibration window."""
    if not cal_df.empty and cal_df["target"].nunique() >= 2 and cal_df["target"].sum() >= 2:
        raw_cal = base_model.predict_proba(cal_df[FEATURE_COLUMNS])[:, 1]
        calibrator = LogisticRegression(C=1.0, max_iter=500)
        calibrator.fit(_probs_to_logits(raw_cal), cal_df["target"].values)
        return calibrator, "platt_sigmoid_embargoed_cal_split"

    # Fallback: calibrate using train split prior shift if calibration split has < 2 positives
    if train_df["target"].nunique() >= 2:
        raw_tr = base_model.predict_proba(train_df[FEATURE_COLUMNS])[:, 1]
        calibrator = LogisticRegression(C=0.5, max_iter=500)
        calibrator.fit(_probs_to_logits(raw_tr), train_df["target"].values)
        return calibrator, "platt_sigmoid_train_prior_fallback"

    return None, "uncalibrated"


def _apply_calibrator(
    raw_probs: np.ndarray,
    calibrator: LogisticRegression | None,
) -> np.ndarray:
    if calibrator is None:
        return raw_probs
    return calibrator.predict_proba(_probs_to_logits(raw_probs))[:, 1]


def _compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> float:
    """Compute Expected Calibration Error (ECE) over quantile bins."""
    if len(y_true) == 0:
        return 0.0
    quantiles = np.linspace(0.0, 1.0, n_bins + 1)
    edges = np.unique(np.quantile(y_prob, quantiles))
    if len(edges) < 2:
        return round(float(abs(y_true.mean() - y_prob.mean())), 4)
    ece = 0.0
    n = len(y_true)
    for i in range(len(edges) - 1):
        lo, hi = edges[i], edges[i + 1]
        if i == len(edges) - 2:
            mask = (y_prob >= lo) & (y_prob <= hi)
        else:
            mask = (y_prob >= lo) & (y_prob < hi)
        if mask.any():
            acc = y_true[mask].mean()
            conf = y_prob[mask].mean()
            ece += (mask.sum() / n) * abs(acc - conf)
    return round(float(ece), 4)


def _compute_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    train_base_rate: float,
    threshold: float = 0.5,
) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    has_both_classes = len(np.unique(y_true)) >= 2

    roc_auc = float(roc_auc_score(y_true, y_prob)) if has_both_classes else 0.5
    pr_auc = float(average_precision_score(y_true, y_prob)) if y_true.sum() > 0 else 0.0
    brier = float(brier_score_loss(y_true, y_prob))
    ref_brier = float(brier_score_loss(y_true, np.full_like(y_prob, train_base_rate, dtype=float)))
    brier_skill = round(1.0 - (brier / max(1e-6, ref_brier)), 4)
    ece = _compute_ece(y_true, y_prob, n_bins=5)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()

    try:
        prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=5, strategy="quantile")
        cal_bins = [
            {
                "mean_predicted": round(float(pp), 4),
                "fraction_positive": round(float(pt), 4),
                "ideal": round(float(pp), 4),
            }
            for pp, pt in zip(prob_pred, prob_true)
        ]
    except Exception:
        cal_bins = []

    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(roc_auc, 4),
        "pr_auc": round(pr_auc, 4),
        "brier_score": round(brier, 4),
        "brier_skill_score": brier_skill,
        "ece": ece,
        "confusion_matrix": cm,
        "calibration_bins": cal_bins,
        "test_support": int(len(y_true)),
        "test_positives": int(y_true.sum()),
    }


def _compute_shap_summary(
    algorithm: str,
    model: Any,
    X_train: pd.DataFrame,
    X_eval: pd.DataFrame,
) -> dict[str, float]:
    sample = X_eval.iloc[: min(150, len(X_eval))]
    try:
        if algorithm in ("xgboost", "random_forest"):
            explainer = shap.TreeExplainer(model)
            vals = explainer.shap_values(sample)
            if isinstance(vals, list):
                arr = np.asarray(vals[1])
            elif getattr(vals, "ndim", 2) == 3:
                arr = np.asarray(vals[:, :, 1])
            else:
                arr = np.asarray(vals)
        else:
            scaler = model.named_steps["scaler"]
            clf = model.named_steps["clf"]
            bg = scaler.transform(X_train.iloc[: min(200, len(X_train))])
            explainer = shap.LinearExplainer(clf, bg)
            arr = np.asarray(explainer.shap_values(scaler.transform(sample)))
        mean_abs = np.mean(np.abs(arr), axis=0)
        return {
            feat: round(float(val), 5)
            for feat, val in sorted(zip(FEATURE_COLUMNS, mean_abs), key=lambda x: x[1], reverse=True)
        }
    except Exception as exc:
        logger.warning("SHAP summary fallback for {}: {}", algorithm, exc)
        return {feat: 0.0 for feat in FEATURE_COLUMNS}


def _within_train_spatial_group_cv_auc(
    estimator_fn,
    train_df: pd.DataFrame,
) -> float | None:
    """Evaluate spatial generalization STRICTLY inside train_df (never touching test_df)."""
    if train_df["bioclimatic_zone"].nunique() < 3 or train_df["target"].sum() < 6:
        return None
    X = train_df[FEATURE_COLUMNS]
    y = train_df["target"].values
    groups = train_df["bioclimatic_zone"].values
    n_splits = min(4, train_df["bioclimatic_zone"].nunique())
    gkf = GroupKFold(n_splits=n_splits)
    aucs: list[float] = []
    for tr_idx, va_idx in gkf.split(X, y, groups):
        y_va = y[va_idx]
        if len(np.unique(y_va)) < 2 or len(np.unique(y[tr_idx])) < 2:
            continue
        est = estimator_fn()
        est.fit(X.iloc[tr_idx], y[tr_idx])
        probs = est.predict_proba(X.iloc[va_idx])[:, 1]
        aucs.append(float(roc_auc_score(y_va, probs)))
    return round(float(np.mean(aucs)), 4) if aucs else None


def train_models_for_horizon(
    db: Session,
    horizon_hours: int,
    version_tag: str | None = None,
) -> list[MLModelRegistry]:
    """Train, calibrate (Platt), and validate LR, RF, and XGBoost for a given horizon."""
    settings = get_settings()
    weather_df, fire_df, regions_df = _load_dataframes_from_db(db)
    pipeline = WildfireDataPipeline(horizon_hours=horizon_hours)
    train_df, cal_df, test_df, quality_report = pipeline.run_splits(weather_df, fire_df, regions_df)

    if train_df.empty or test_df.empty or train_df["target"].sum() < 2:
        raise RuntimeError(
            f"Insufficient labeled wildfire samples to train horizon {horizon_hours}h "
            f"(train={len(train_df)}, positives={int(train_df['target'].sum()) if not train_df.empty else 0})."
        )

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df["target"].values
    X_test = test_df[FEATURE_COLUMNS]
    y_test = test_df["target"].values

    neg_count = int((y_train == 0).sum())
    pos_count = max(1, int((y_train == 1).sum()))
    train_base_rate = pos_count / len(y_train)
    pos_weight = min(25.0, neg_count / pos_count)

    version = version_tag or datetime.now(timezone.utc).strftime("v%Y%m%d.%H%M")

    candidates: list[tuple[str, str, Any]] = [
        (
            "logistic_regression",
            "Logistic Regression Baseline (Platt Calibrated)",
            lambda: Pipeline(
                [
                    ("scaler", StandardScaler()),
                    (
                        "clf",
                        LogisticRegression(
                            class_weight="balanced",
                            max_iter=1000,
                            C=0.8,
                            random_state=42,
                        ),
                    ),
                ]
            ),
        ),
        (
            "random_forest",
            "Random Forest Classifier (Platt Calibrated)",
            lambda: RandomForestClassifier(
                n_estimators=160,
                max_depth=10,
                min_samples_leaf=4,
                class_weight="balanced_subsample",
                random_state=42,
                n_jobs=-1,
            ),
        ),
        (
            "xgboost",
            "XGBoost Gradient Boosted Trees (Platt Calibrated)",
            lambda: XGBClassifier(
                n_estimators=160,
                max_depth=5,
                learning_rate=0.06,
                subsample=0.85,
                colsample_bytree=0.85,
                scale_pos_weight=pos_weight,
                eval_metric="logloss",
                random_state=42,
                n_jobs=2,
            ),
        ),
    ]

    db.query(MLModelRegistry).filter(MLModelRegistry.horizon_hours == horizon_hours).update(
        {"is_active": False}
    )

    trained_records: list[tuple[MLModelRegistry, float]] = []
    model_dir: Path = settings.model_path

    for algo, display_name, factory in candidates:
        base_model = factory()
        base_model.fit(X_train, y_train)
        calibrator, cal_method = _fit_platt_calibrator(base_model, cal_df, train_df)

        raw_test_probs = base_model.predict_proba(X_test)[:, 1]
        cal_test_probs = _apply_calibrator(raw_test_probs, calibrator)

        metrics = _compute_metrics(
            y_test,
            cal_test_probs,
            train_base_rate=train_base_rate,
            threshold=settings.threshold_high,
        )
        metrics["calibration_method"] = cal_method
        metrics["embargo_days"] = quality_report.embargo_days
        metrics["spatial_cv_roc_auc"] = _within_train_spatial_group_cv_auc(factory, train_df)
        metrics["quality_report"] = quality_report.to_dict()

        shap_summary = _compute_shap_summary(algo, base_model, X_train, X_test)

        artifact_file = model_dir / f"pyrion_{algo}_{horizon_hours}h_{version}.joblib"
        payload = {
            "model": base_model,
            "calibrator": calibrator,
            "calibration_method": cal_method,
            "algorithm": algo,
            "horizon_hours": horizon_hours,
            "version": version,
            "feature_columns": FEATURE_COLUMNS,
            "background_sample": X_train.iloc[: min(100, len(X_train))].copy(),
            "positive_base_rate": round(train_base_rate, 4),
            "data_origins": quality_report.data_origins_present,
        }
        joblib.dump(payload, artifact_file)

        provenance_str = (
            f"Origins: {', '.join(quality_report.data_origins_present)} | "
            f"Train={len(train_df)} Cal={len(cal_df)} Test={len(test_df)} (Embargo={quality_report.embargo_days}d) | "
            f"Calibration={cal_method}"
        )

        rec = MLModelRegistry(
            model_name=f"{display_name} ({horizon_hours}h)",
            algorithm=algo,
            version=version,
            horizon_hours=horizon_hours,
            is_active=False,
            artifact_path=str(artifact_file),
            training_samples=int(len(train_df)),
            positive_samples=pos_count,
            feature_names_json=FEATURE_COLUMNS,
            metrics_json=metrics,
            shap_summary_json=shap_summary,
            dataset_provenance=provenance_str,
            trained_at=datetime.now(timezone.utc),
        )
        db.add(rec)
        db.flush()

        # Champion selection balances discrimination (ROC-AUC, PR-AUC) and calibration (1 - Brier)
        score = (metrics["roc_auc"] * 0.45) + (metrics["pr_auc"] * 0.35) + ((1.0 - metrics["brier_score"]) * 0.20)
        trained_records.append((rec, score))
        logger.info(
            "Trained {} ({}h): ROC-AUC={} PR-AUC={} Brier={} ECE={} ({})",
            algo,
            horizon_hours,
            metrics["roc_auc"],
            metrics["pr_auc"],
            metrics["brier_score"],
            metrics["ece"],
            cal_method,
        )

    best_rec, _ = max(trained_records, key=lambda item: item[1])
    best_rec.is_active = True
    db.commit()
    return [r for r, _ in trained_records]


def run_cli() -> None:
    parser = argparse.ArgumentParser(description="Train PYRION wildfire risk models.")
    parser.add_argument(
        "--horizons",
        type=int,
        nargs="+",
        default=[24, 48, 72],
        help="Forecast horizons in hours (supported: 24, 48, 72).",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        for h in args.horizons:
            train_models_for_horizon(db, horizon_hours=h)
    finally:
        db.close()


if __name__ == "__main__":
    run_cli()
