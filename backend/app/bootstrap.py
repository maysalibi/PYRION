"""Idempotent database bootstrapper for regions, data sources, demonstration baseline, and initial ML models."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from loguru import logger
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.security import hash_password
from backend.app.db.models import (
    AlertRule,
    DataSource,
    FireObservation,
    IngestionRun,
    MLModelRegistry,
    NotificationPreference,
    Region,
    RiskPrediction,
    User,
    WeatherObservation,
)
from backend.app.db.session import SessionLocal, init_db_schema
from backend.app.geo.spatial_utils import get_region_polygon, load_governorate_geojson_map
from backend.app.geo.tunisia_catalog import TUNISIA_GOVERNORATES
from backend.app.services.alert_service import evaluate_prediction_for_alerts
from backend.app.services.demo_data import generate_demonstration_weather_and_fires
from backend.app.services.geo_datasets import DATASET_PROVENANCE_CATALOG
from ml.inference import predictor
from ml.train import train_models_for_horizon


def ensure_users(db: Session) -> None:
    settings = get_settings()
    bootstrap_accounts = [
        (settings.pyrion_bootstrap_admin_email, "PYRION Administrator", settings.pyrion_bootstrap_admin_password, "admin"),
        (settings.pyrion_bootstrap_analyst_email, "PYRION Lead Analyst", settings.pyrion_bootstrap_analyst_password, "analyst"),
    ]
    for email, name, pwd, role in bootstrap_accounts:
        existing = db.query(User).filter(User.email == email).first()
        if existing is None:
            user = User(
                email=email,
                full_name=name,
                hashed_password=hash_password(pwd),
                role=role,
                is_active=True,
            )
            db.add(user)
            db.flush()
            db.add(NotificationPreference(user_id=user.id))
    db.commit()


def ensure_regions(db: Session) -> list[Region]:
    settings = get_settings()
    geodata_dir = settings.data_path / "geodata"
    geojson_map = load_governorate_geojson_map(geodata_dir)

    existing_count = db.query(Region).count()
    if existing_count == 0:
        for item in TUNISIA_GOVERNORATES:
            geom = get_region_polygon(item, geojson_map)
            db.add(
                Region(
                    code=item["code"],
                    name=item["name"],
                    name_local=item["name_local"],
                    country_code="TUN",
                    region_type="governorate",
                    bioclimatic_zone=item["bioclimatic_zone"],
                    centroid_lat=item["centroid_lat"],
                    centroid_lon=item["centroid_lon"],
                    area_km2=item["area_km2"],
                    forest_cover_pct=item["forest_cover_pct"],
                    mean_elevation_m=item["mean_elevation_m"],
                    mean_slope_deg=item["mean_slope_deg"],
                    dominant_land_cover=item["dominant_land_cover"],
                    geometry_geojson=geom,
                )
            )
        db.commit()
    elif geojson_map:
        # Upgrade fallback geometries if real GeoJSON file is present
        for reg in db.query(Region).all():
            if reg.code in geojson_map:
                reg.geometry_geojson = geojson_map[reg.code]
        db.commit()

    return db.query(Region).order_by(Region.code).all()


def ensure_data_sources(db: Session) -> None:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    for src in DATASET_PROVENANCE_CATALOG:
        row = db.query(DataSource).filter(DataSource.name == src["name"]).first()
        if src["name"] == "nasa_firms":
            status = "configured" if settings.firms_configured else "sample_mode"
            cfg = {"api_key_configured": settings.firms_configured, "default_source": settings.nasa_firms_default_source}
        elif src["name"] == "copernicus_era5":
            status = "configured" if settings.cds_configured else "sample_mode"
            cfg = {"cds_key_configured": settings.cds_configured, "cds_url": settings.cds_api_url}
        elif src["name"] == "tunisia_dem_ndvi":
            status = "configured"
            cfg = {"regions_loaded": db.query(Region).count()}
        else:
            status = "sample_mode"
            cfg = {"seed": 42, "explicitly_labeled": True}

        if row is None:
            row = DataSource(
                name=src["name"],
                display_name=src["display_name"],
                provider=src["provider"],
                status=status,
                is_active=True,
                last_sync_at=now if status == "configured" else None,
                records_count=0,
                spatial_resolution=src["spatial_resolution"],
                temporal_coverage=src["temporal_coverage"],
                license_info=src["license_info"],
                provenance_notes=src["provenance_notes"],
                config_summary=cfg,
            )
            db.add(row)
        else:
            row.status = status
            row.config_summary = cfg
    db.commit()


def ensure_alert_rules(db: Session) -> None:
    settings = get_settings()
    if db.query(AlertRule).count() == 0:
        db.add(
            AlertRule(
                name="Tunisia National High Wildfire Risk (24h)",
                region_id=None,
                horizon_hours=24,
                probability_threshold=settings.default_alert_threshold,
                min_severity="High",
                is_enabled=True,
                notify_in_app=True,
            )
        )
        db.add(
            AlertRule(
                name="Tunisia National Moderate-High Watch (48h)",
                region_id=None,
                horizon_hours=48,
                probability_threshold=max(0.45, settings.threshold_moderate),
                min_severity="Moderate",
                is_enabled=True,
                notify_in_app=True,
            )
        )
        db.commit()


def ensure_initial_dataset_and_models(db: Session) -> None:
    regions = ensure_regions(db)
    ensure_data_sources(db)
    ensure_alert_rules(db)

    if db.query(WeatherObservation).count() == 0:
        logger.info("Seeding reproducible demonstration meteorological & thermal anomaly baseline (seed=42)...")
        run = IngestionRun(
            source_name="demo_simulator",
            status="running",
            data_origin="simulated_demonstration",
        )
        db.add(run)
        db.flush()

        weather_rows, fire_rows = generate_demonstration_weather_and_fires(regions)
        for w in weather_rows:
            w["ingestion_run_id"] = run.id
        for f in fire_rows:
            f["ingestion_run_id"] = run.id

        db.bulk_insert_mappings(WeatherObservation, weather_rows)
        db.bulk_insert_mappings(FireObservation, fire_rows)

        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        run.records_fetched = len(weather_rows) + len(fire_rows)
        run.records_inserted = len(weather_rows) + len(fire_rows)
        run.quality_report_json = {
            "weather_rows": len(weather_rows),
            "fire_rows": len(fire_rows),
            "filtered_non_wildfire_thermal": sum(
                1 for f in fire_rows if f["observation_type"] == "filtered_non_wildfire_thermal"
            ),
            "note": "Deterministic demonstration dataset (seed=42), explicitly tagged as simulated_demonstration.",
        }

        demo_src = db.query(DataSource).filter(DataSource.name == "demo_simulator").first()
        if demo_src:
            demo_src.last_sync_at = datetime.now(timezone.utc)
            demo_src.records_count = len(weather_rows) + len(fire_rows)
        db.commit()

    if db.query(MLModelRegistry).count() == 0:
        logger.info("Training initial calibrated ML models for 24h, 48h, and 72h horizons...")
        for h in (24, 48, 72):
            train_models_for_horizon(db, horizon_hours=h, version_tag="v2.0.0")

    # Future risk predictions use live Open-Meteo NWP forecasts ONLY (never historical ERA5/demo weather).
    settings = get_settings()
    if (
        settings.pyrion_env != "test"
        and settings.enable_live_forecast
        and db.query(RiskPrediction).filter(RiskPrediction.data_origin == "real_forecast").count() == 0
    ):
        try:
            from backend.app.api.v1.predictions import list_latest_predictions

            logger.info("Fetching live Open-Meteo NWP forecast snapshot for 24h horizon...")
            list_latest_predictions(horizon_hours=24, refresh=True, db=db)
        except Exception as exc:
            logger.warning("Live NWP forecast unavailable during bootstrap (future predictions gated): {}", exc)


def run_bootstrap() -> None:
    init_db_schema()
    db = SessionLocal()
    try:
        ensure_users(db)
        ensure_initial_dataset_and_models(db)
    finally:
        db.close()


if __name__ == "__main__":
    run_bootstrap()
