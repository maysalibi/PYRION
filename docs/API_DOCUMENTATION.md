# PYRION — REST API Documentation

Base URL: `/api/v1` (Interactive OpenAPI docs available at `/api/docs` and `/api/redoc` when running).

## Authentication & RBAC
- `POST /api/v1/auth/login` — Authenticate with email & password, returns JWT Bearer token.
- `GET /api/v1/auth/me` — Inspect current authenticated user & role (`viewer`, `analyst`, `admin`).

## Operational & Geospatial Endpoints
- `GET /api/v1/health` — Service, database backend (`postgresql_postgis` or `sqlite_local`), and external API configuration status.
- `GET /api/v1/dashboard/overview?horizon_hours=24&region_id=` — Command Center KPIs, high-risk governorates, environmental snapshot, and model/ingestion status.
- `GET /api/v1/regions` — List all 24 Tunisian governorates + metadata.
- `GET /api/v1/regions/geojson` — Export RFC 7946 GeoJSON FeatureCollection of all monitored regions.
- `POST /api/v1/regions/import-geojson` *(Analyst)* — Validate & import custom GeoJSON boundaries.

## Fire Observations & Environment
- `GET /api/v1/fires?days=30&region_id=&min_confidence=0&include_filtered=false` — Satellite thermal anomalies with provenance & filter flags.
- `GET /api/v1/fires/historical` — Historical thermal anomaly archive filtered by date range, region, and confidence.
- `GET /api/v1/fires/clusters?days=90` — Aggregated 0.15° spatial clusters.
- `POST /api/v1/fires/{fire_id}/confirm` *(Analyst)* — Toggle operator-verified wildfire incident status.
- `GET /api/v1/weather` & `GET /api/v1/weather/trends?region_id=&days=90` — ERA5-aligned temperature, RH, wind, precipitation, soil moisture, NDVI, VPD, and dryness index.

## Predictions, Analytics & Models
- `GET /api/v1/predictions?horizon_hours=24` — Latest regional predictions for validated horizon (`24`, `48`, or `72`).
- `GET /api/v1/predictions/grid?horizon_hours=24` — GeoJSON FeatureCollection enriched with predicted risk probabilities for MapLibre rendering.
- `POST /api/v1/predictions/run` — Execute live inference for a region + horizon (with optional meteorological sensitivity overrides) and return SHAP attributions.
- `GET /api/v1/predictions/history` — Historical prediction inference log.
- `GET /api/v1/analytics` — Seasonal distribution, year-over-year counts, regional hotspots, and Pearson meteorological correlations.
- `GET /api/v1/models` — Model registry, evaluation metrics, calibration bins, and global SHAP summaries.
- `POST /api/v1/models/train` *(Admin)* — Trigger 10-stage pipeline & retrain LR, RF, and XGBoost models.
- `POST /api/v1/models/{model_id}/activate` *(Admin)* — Promote a registered model version to active champion.

## Alerts, Datasets & Reports
- `GET /api/v1/alerts` — List risk alerts filtered by status and severity.
- `POST /api/v1/alerts/{alert_id}/acknowledge` *(Analyst)* — Acknowledge or resolve an alert with audit note.
- `GET /api/v1/alerts/rules` & `PATCH /api/v1/alerts/rules/{rule_id}` *(Analyst)* — View & configure alert probability thresholds.
- `GET /api/v1/alerts/preferences` & `PUT /api/v1/alerts/preferences` — Notification preferences (explicitly reports SMTP/push unconfigured).
- `GET /api/v1/datasets` — Safe connectivity summary (no secret keys), origin counts, and ingestion run history.
- `GET /api/v1/datasets/quality-report?horizon_hours=24` — Live 10-stage pipeline data quality audit report.
- `POST /api/v1/datasets/sync/firms` *(Analyst)* — Sync live NASA FIRMS Area feed when `NASA_FIRMS_MAP_KEY` is configured.
- `POST /api/v1/datasets/upload/firms-csv` *(Analyst)* — Ingest uploaded NASA FIRMS CSV file.
- `POST /api/v1/datasets/upload/era5-netcdf` *(Analyst)* — Ingest & spatially align uploaded Copernicus ERA5 NetCDF (`.nc`) file.
- `GET /api/v1/reports`, `POST /api/v1/reports/generate`, `GET /api/v1/reports/{id}/download` — Generate and download PDF (ReportLab) and CSV intelligence reports.
- `GET /api/v1/audit-logs` *(Admin)* — View administrative & analytical audit log trail.
