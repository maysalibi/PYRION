"""ML pipeline, horizon validation, and SHAP explainability tests."""

import pytest

from backend.app.db.session import SessionLocal
from ml.inference import ModelUnavailableError, classify_risk_category, predictor


def test_supported_horizons_trained_and_predictable(client):
    res = client.get("/api/v1/models")
    assert res.status_code == 200
    models = res.json()
    horizons_active = {m["horizon_hours"] for m in models if m["is_active"]}
    assert horizons_active == {24, 48, 72}

    for m in models:
        assert "roc_auc" in m["metrics"]
        assert "pr_auc" in m["metrics"]
        assert "brier_score" in m["metrics"]
        assert "ece" in m["metrics"]
        assert "calibration_method" in m["metrics"]
        assert "confusion_matrix" in m["metrics"]
        assert len(m["shap_summary"]) > 0


def test_live_nwp_forecast_aggregation_and_prediction(client, monkeypatch):
    from backend.app.services.forecast_client import forecast_client

    def _fake_fetch(regions, horizon_hours, antecedent_by_region=None):
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)
        return {
            r.id: {
                "observed_at": now,
                "temperature_c": 34.0,
                "dewpoint_c": 12.0,
                "relative_humidity_pct": 28.0,
                "wind_speed_ms": 7.5,
                "wind_direction_deg": 210.0,
                "precipitation_mm": 0.0,
                "precip_7d_mm": 0.0,
                "precip_30d_mm": 2.0,
                "soil_moisture_m3m3": 0.12,
                "ndvi": 0.35,
                "vpd_kpa": 3.8,
                "drought_index": 72.0,
                "source_name": "open_meteo_nwp",
                "weather_basis": "live_nwp_forecast",
                "data_origin": "real_forecast",
            }
            for r in regions
        }

    forecast_client.clear_cache()
    monkeypatch.setattr(forecast_client, "fetch_batch_forecasts", _fake_fetch)

    res = client.get("/api/v1/predictions?horizon_hours=24&refresh=true")
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 24
    assert items[0]["weather_basis"] == "live_nwp_forecast"
    assert items[0]["data_origin"] == "real_forecast"


def test_forecast_gating_never_substitutes_era5(client, monkeypatch):
    from backend.app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "enable_live_forecast", False)

    res = client.get("/api/v1/predictions?horizon_hours=24&refresh=true")
    assert res.status_code == 503
    assert "ERA5" in res.json()["detail"] or "disabled" in res.json()["detail"].lower()

    regs = client.get("/api/v1/regions").json()
    run_live = client.post(
        "/api/v1/predictions/run",
        json={"region_id": regs[0]["id"], "horizon_hours": 24, "mode": "live_forecast"},
    )
    assert run_live.status_code == 503


def test_unsupported_horizon_rejected_honestly(client):
    db = SessionLocal()
    try:
        with pytest.raises(ModelUnavailableError):
            predictor.get_active_model(db, 96)
    finally:
        db.close()

    res = client.get("/api/v1/predictions?horizon_hours=96")
    assert res.status_code == 400


def test_risk_category_mapping():
    assert classify_risk_category(0.05) == "Very Low"
    assert classify_risk_category(0.20) == "Low"
    assert classify_risk_category(0.42) == "Moderate"
    assert classify_risk_category(0.65) == "High"
    assert classify_risk_category(0.88) == "Extreme"
