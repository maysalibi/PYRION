# PYRION — System Architecture

## 1. Architectural Overview

PYRION follows a modular four-tier full-stack architecture separating geospatial presentation, API orchestration & RBAC security, spatiotemporal data engineering / ML inference, and persistent relational-geospatial storage:

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Frontend (React 18 + TypeScript + Vite + Tailwind + MapLibre + Recharts)│
│ 10 Operational Modules · Dark Aerospace Telemetry UI · GeoJSON Tools    │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ HTTPS / REST JSON (/api/v1)
┌───────────────────────────────────▼─────────────────────────────────────┐
│ Backend API (FastAPI + Pydantic v2 + SlowAPI Rate Limiter + JWT RBAC)   │
│ Auth · Regions · Fires · Weather · Predictions · Analytics · Alerts     │
│ Model Registry · Data Ingestion · PDF/CSV Report Generator (ReportLab)  │
└───────────────┬───────────────────────────────────┬─────────────────────┘
                │                                   │
┌───────────────▼────────────────┐   ┌──────────────▼─────────────────────┐
│ Data Engineering & ML Engine   │   │ Persistence (PostgreSQL + PostGIS) │
│ - NASA FIRMS CSV Client/Filter │   │ - 13 relational + spatial tables   │
│ - Copernicus ERA5 NetCDF Parser│   │ - Alembic schema migrations        │
│ - Rasterio DEM/Slope/NDVI      │   │ - AuditLog & Provenance tracking   │
│ - 10-Stage Leak-Free Pipeline  │   │ - SQLite local dev fallback        │
│ - LR / RF / XGBoost + SHAP     │   └────────────────────────────────────┘
└────────────────────────────────┘
```

## 2. International Extensibility

While initialized with Tunisia's 24 governorates (`country_code = "TUN"`), `regions` supports multi-country GeoJSON polygon ingestion (`/api/v1/regions/import-geojson`), CRS validation (`EPSG:4326` WGS84), and generalized spatial-temporal ERA5/FIRMS alignment without hardcoded national assumptions in the ML feature pipeline.

## 3. Security Controls

- **Zero Credential Leakage:** `NASA_FIRMS_MAP_KEY` and `CDS_API_KEY` are read solely from environment variables on the backend; `/api/v1/datasets` returns only boolean configuration flags.
- **Role-Based Access Control (RBAC):** Read-only intelligence views are separated from mutation endpoints (`analyst` role for ingestion, alert rule edits, alert acknowledgement, and fire confirmation; `admin` role for model training, activation, and audit logs).
- **Rate Limiting & Safe Error Handling:** SlowAPI limits requests (`240/minute` default); global exception handlers suppress internal stack traces from HTTP responses while writing structured logs via Loguru.
- **Audit Logging:** Administrative and analytical state mutations (`user_login`, `acknowledge_alert`, `update_alert_rule`, `train_ml_models`, `upload_firms_csv`, `upload_era5_netcdf`, `generate_report`) are recorded in `audit_logs`.
