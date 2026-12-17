"""Data Management, API connectivity status, ingestion, file upload, and data quality reports."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.core.security import record_audit_log, require_role
from backend.app.db.models import DataSource, FireObservation, IngestionRun, Region, User, WeatherObservation
from backend.app.db.session import get_db
from backend.app.geo.spatial_utils import find_region_for_point
from backend.app.schemas import FirmsSyncRequest
from backend.app.services.era5_client import CopernicusEra5Client, parse_era5_netcdf
from backend.app.services.firms_client import NasaFirmsClient, parse_firms_csv
from backend.app.services.forecast_client import forecast_client
from ml.pipeline import WildfireDataPipeline
from ml.train import _load_dataframes_from_db

router = APIRouter(prefix="/datasets", tags=["Data Management & Ingestion"])


def _insert_fire_rows(
    db: Session,
    rows: list[dict[str, Any]],
    regions: list[Region],
    run: IngestionRun,
) -> tuple[int, int]:
    inserted = 0
    rejected = 0
    for row in rows:
        exists = db.query(FireObservation.id).filter(FireObservation.external_id == row["external_id"]).first()
        if exists is not None:
            rejected += 1
            continue
        reg = find_region_for_point(row["latitude"], row["longitude"], regions)
        row["region_id"] = reg.id if reg else None
        row["ingestion_run_id"] = run.id
        db.add(FireObservation(**row))
        inserted += 1
    return inserted, rejected


@router.get("")
def get_data_management_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    sources = db.query(DataSource).order_by(DataSource.id).all()
    runs = db.query(IngestionRun).order_by(IngestionRun.started_at.desc()).limit(25).all()

    origin_counts_fires = {}
    for origin in ("real_observation", "user_upload", "simulated_demonstration"):
        origin_counts_fires[origin] = (
            db.query(FireObservation).filter(FireObservation.data_origin == origin).count()
        )
    origin_counts_weather = {}
    for origin in ("real_observation", "user_upload", "simulated_demonstration"):
        origin_counts_weather[origin] = (
            db.query(WeatherObservation).filter(WeatherObservation.data_origin == origin).count()
        )

    return {
        "connectivity": {
            "nasa_firms": {
                "configured": settings.firms_configured,
                "default_source": settings.nasa_firms_default_source,
                "setup_env_var": "NASA_FIRMS_MAP_KEY",
                "registration_url": "https://firms.modaps.eosdis.nasa.gov/api/area/",
            },
            "copernicus_cds": {
                "configured": settings.cds_configured,
                "cds_url": settings.cds_api_url,
                "setup_env_var": "CDS_API_KEY",
                "registration_url": "https://cds.climate.copernicus.eu/",
                "role": "Historical Reanalysis ONLY (never substituted as future forecast)",
            },
            "open_meteo_forecast": forecast_client.status_summary(),
        },
        "sources": [
            {
                "id": s.id,
                "name": s.name,
                "display_name": s.display_name,
                "provider": s.provider,
                "status": s.status,
                "last_sync_at": s.last_sync_at.isoformat() if s.last_sync_at else None,
                "records_count": s.records_count,
                "spatial_resolution": s.spatial_resolution,
                "temporal_coverage": s.temporal_coverage,
                "license_info": s.license_info,
                "provenance_notes": s.provenance_notes,
                "config_summary": s.config_summary,
            }
            for s in sources
        ],
        "record_counts_by_origin": {
            "fire_observations": origin_counts_fires,
            "weather_observations": origin_counts_weather,
        },
        "ingestion_history": [
            {
                "id": r.id,
                "source_name": r.source_name,
                "status": r.status,
                "data_origin": r.data_origin,
                "started_at": r.started_at.isoformat(),
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                "records_fetched": r.records_fetched,
                "records_inserted": r.records_inserted,
                "records_rejected": r.records_rejected,
                "quality_report": r.quality_report_json,
                "error_message": r.error_message,
            }
            for r in runs
        ],
    }


@router.get("/quality-report")
def run_data_quality_report(
    horizon_hours: int = 24,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if horizon_hours not in (24, 48, 72):
        raise HTTPException(status_code=400, detail="horizon_hours must be 24, 48, or 72.")
    weather_df, fire_df, regions_df = _load_dataframes_from_db(db)
    pipeline = WildfireDataPipeline(horizon_hours=horizon_hours)
    _, _, report = pipeline.run(weather_df, fire_df, regions_df)
    return report.to_dict()


@router.post("/sync/firms")
async def sync_nasa_firms(
    payload: FirmsSyncRequest,
    request: Request,
    user: User = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    client = NasaFirmsClient()
    if not client.is_configured():
        raise HTTPException(
            status_code=400,
            detail=(
                "NASA_FIRMS_MAP_KEY is not configured in environment variables. "
                "Set NASA_FIRMS_MAP_KEY in .env or upload a downloaded FIRMS CSV."
            ),
        )

    run = IngestionRun(
        source_name="nasa_firms",
        status="running",
        data_origin="real_observation",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        rows, parse_errors = await client.fetch_area_observations(
            day_range=payload.day_range,
            source=payload.source,
        )
        regions = db.query(Region).all()
        inserted, skipped = _insert_fire_rows(db, rows, regions, run)

        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        run.records_fetched = len(rows) + len(parse_errors)
        run.records_inserted = inserted
        run.records_rejected = skipped + len(parse_errors)
        run.quality_report_json = {"parse_errors": parse_errors[:20], "duplicates_skipped": skipped}

        src = db.query(DataSource).filter(DataSource.name == "nasa_firms").first()
        if src:
            src.status = "configured"
            src.last_sync_at = run.completed_at
            src.records_count = db.query(FireObservation).filter(FireObservation.data_origin == "real_observation").count()

        record_audit_log(
            db=db,
            action="sync_nasa_firms",
            resource_type="ingestion_run",
            resource_id=str(run.id),
            details={"inserted": inserted, "source": payload.source},
            user=user,
            request=request,
        )
        db.commit()
        return {"status": "completed", "run_id": run.id, "inserted": inserted, "skipped": skipped}
    except Exception as exc:
        run.status = "failed"
        run.completed_at = datetime.now(timezone.utc)
        run.error_message = str(exc)[:500]
        db.commit()
        raise HTTPException(status_code=502, detail=f"NASA FIRMS sync failed: {exc}")


@router.post("/upload/firms-csv")
async def upload_firms_csv(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw_bytes = await file.read()
    try:
        csv_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Uploaded CSV must be UTF-8 encoded.")

    run = IngestionRun(
        source_name="nasa_firms_csv_upload",
        status="running",
        data_origin="user_upload",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    rows, errors = parse_firms_csv(csv_text, data_origin="user_upload")
    if not rows:
        run.status = "failed"
        run.completed_at = datetime.now(timezone.utc)
        run.error_message = "; ".join(errors[:5]) or "No valid FIRMS rows parsed."
        db.commit()
        raise HTTPException(status_code=400, detail=run.error_message)

    regions = db.query(Region).all()
    inserted, skipped = _insert_fire_rows(db, rows, regions, run)
    run.status = "completed"
    run.completed_at = datetime.now(timezone.utc)
    run.records_fetched = len(rows) + len(errors)
    run.records_inserted = inserted
    run.records_rejected = skipped + len(errors)
    run.quality_report_json = {"parse_errors": errors[:20], "duplicates_skipped": skipped}

    record_audit_log(
        db=db,
        action="upload_firms_csv",
        resource_type="ingestion_run",
        resource_id=str(run.id),
        details={"filename": file.filename, "inserted": inserted},
        user=user,
        request=request,
    )
    db.commit()
    return {"status": "completed", "run_id": run.id, "inserted": inserted, "skipped": skipped, "errors": errors[:10]}


@router.post("/upload/era5-netcdf")
async def upload_era5_netcdf(
    request: Request,
    file: UploadFile = File(...),
    user: User = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    settings = get_settings()
    raw_dir: Path = settings.data_path / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(file.filename or "era5_upload.nc").name
    dest = raw_dir / f"upload_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{safe_name}"
    dest.write_bytes(await file.read())

    run = IngestionRun(
        source_name="copernicus_era5_netcdf",
        status="running",
        data_origin="user_upload",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        regions = db.query(Region).all()
        records, errors = parse_era5_netcdf(dest, regions, data_origin="user_upload")
        for rec in records:
            rec["ingestion_run_id"] = run.id
        db.bulk_insert_mappings(WeatherObservation, records)
        run.status = "completed"
        run.completed_at = datetime.now(timezone.utc)
        run.records_fetched = len(records) + len(errors)
        run.records_inserted = len(records)
        run.records_rejected = len(errors)
        run.quality_report_json = {"errors": errors[:20]}

        record_audit_log(
            db=db,
            action="upload_era5_netcdf",
            resource_type="ingestion_run",
            resource_id=str(run.id),
            details={"filename": safe_name, "inserted": len(records)},
            user=user,
            request=request,
        )
        db.commit()
        return {"status": "completed", "run_id": run.id, "inserted": len(records), "errors": errors[:10]}
    except Exception as exc:
        run.status = "failed"
        run.completed_at = datetime.now(timezone.utc)
        run.error_message = str(exc)[:500]
        db.commit()
        raise HTTPException(status_code=400, detail=f"NetCDF ingestion failed: {exc}")
