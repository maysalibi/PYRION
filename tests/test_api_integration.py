"""End-to-end FastAPI, PostgreSQL/SQLite, RBAC security, and PDF/CSV report tests."""

from backend.app.core.config import get_settings


def _get_token(client, email: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return resp.json()["access_token"]


def test_health_and_command_center(client):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "healthy"
    assert body["database_connected"] is True

    ov = client.get("/api/v1/dashboard/overview?horizon_hours=24")
    assert ov.status_code == 200
    data = ov.json()
    assert data["kpis"]["monitored_regions_count"] == 24
    assert data["data_mode"] == "simulated_demonstration"
    assert data["forecast_available"] is False
    assert data["all_region_risks"] == []


def test_regions_fires_weather_and_analytics(client):
    regs = client.get("/api/v1/regions")
    assert regs.status_code == 200
    assert len(regs.json()) == 24

    gj = client.get("/api/v1/regions/geojson")
    assert gj.status_code == 200
    assert gj.json()["type"] == "FeatureCollection"
    assert len(gj.json()["features"]) == 24

    fires = client.get("/api/v1/fires?days=365&include_filtered=true")
    assert fires.status_code == 200
    assert fires.json()["total"] > 0

    trends = client.get("/api/v1/weather/trends?days=90")
    assert trends.status_code == 200
    assert len(trends.json()["series"]) > 20

    analytics = client.get("/api/v1/analytics")
    assert analytics.status_code == 200
    assert len(analytics.json()["seasonal_pattern"]) == 12
    assert len(analytics.json()["meteorological_correlations"]) >= 4


def test_prediction_run_and_shap_output(client):
    regs = client.get("/api/v1/regions").json()
    jendouba = next(r for r in regs if r["code"] == "TN-32")

    res = client.post(
        "/api/v1/predictions/run",
        json={
            "region_id": jendouba["id"],
            "horizon_hours": 48,
            "mode": "scenario_replay",
            "temperature_override_c": 41.0,
            "humidity_override_pct": 16.0,
            "wind_speed_override_ms": 11.0,
        },
    )
    assert res.status_code == 200
    pred = res.json()
    assert 0.0 <= pred["probability"] <= 1.0
    assert pred["weather_basis"] == "scenario_replay_historical_baseline"
    assert len(pred["shap_contributions"]) > 0
    assert "NOT prove physical causation" in pred["limitations_note"]


def test_rbac_protection_and_dataset_secrets_hidden(client):
    # Unauthenticated protected write must return 401
    unauth = client.post("/api/v1/models/train", json={"horizons": [24]})
    assert unauth.status_code == 401

    ds = client.get("/api/v1/datasets")
    assert ds.status_code == 200
    ds_text = ds.text
    assert "NASA_FIRMS_MAP_KEY" in ds_text
    assert "secret" not in ds_text.lower()

    settings = get_settings()
    analyst_token = _get_token(
        client,
        settings.pyrion_bootstrap_analyst_email,
        settings.pyrion_bootstrap_analyst_password,
    )
    # Analyst cannot retrain models (requires admin), gets 403
    forbidden = client.post(
        "/api/v1/models/train",
        json={"horizons": [24]},
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert forbidden.status_code == 403

    # Analyst can update alert rule threshold
    rules = client.get("/api/v1/alerts/rules").json()
    assert len(rules) >= 1
    patch = client.patch(
        f"/api/v1/alerts/rules/{rules[0]['id']}",
        json={"probability_threshold": 0.55},
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert patch.status_code == 200
    assert patch.json()["probability_threshold"] == 0.55


def test_pdf_and_csv_report_generation(client):
    for fmt in ("pdf", "csv"):
        gen = client.post(
            "/api/v1/reports/generate",
            json={
                "title": f"PYRION QA Report ({fmt.upper()})",
                "period_start": "2026-01-01",
                "period_end": "2026-12-16",
                "horizon_hours": 24,
                "format": fmt,
            },
        )
        assert gen.status_code == 200
        dl_url = gen.json()["download_url"]
        dl = client.get(dl_url)
        assert dl.status_code == 200
        if fmt == "pdf":
            assert dl.content.startswith(b"%PDF")
        else:
            assert "Data Provenance" in dl.text or "Limitations" in dl.text
