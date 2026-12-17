# PYRION — Geospatial Wildfire Intelligence

**Predict. Understand. Protect.**

PYRION is an AI-powered environmental intelligence and wildfire early-warning platform initially focused on **Tunisia** (all 24 governorates across Kroumirie-Mogods, Tunisian Dorsal, Cap Bon, Central Steppe, and Saharan zones), designed with an internationally extensible geospatial architecture.

## Core Analytical Distinctions

PYRION strictly separates four distinct intelligence products and never presents weather-based statistical risk estimates as confirmed fire ignitions:

1. **Active Fire Detection (NASA FIRMS):** Satellite radiant heat / thermal anomaly observations (VIIRS S-NPP, NOAA-20, MODIS), filtered for known industrial flares and low-confidence noise. Never automatically equated with confirmed wildfire ignitions.
2. **Historical Wildfire Analysis:** Seasonal patterns, governorate hotspots, year-over-year comparisons, and empirical meteorological correlations.
3. **Short-Term Wildfire Occurrence Risk Prediction (24h, 48h, 72h):** Calibrated ML occurrence probabilities (Logistic Regression, Random Forest, XGBoost) with SHAP feature attributions, uncertainty margins, and data freshness tracking.
4. **Environmental Risk Assessment:** ERA5-aligned 2m temperature, derived relative humidity, vapor pressure deficit (VPD), 10m wind speed/direction, precipitation deficits, topsoil moisture, and NDVI vegetation indicators.

## Repository Structure

```text
PYRION/
├── backend/              # FastAPI REST API, RBAC auth, alert engine, PDF/CSV report generator
├── ml/                   # 10-stage data pipeline, independent training CLI, SHAP inference engine
├── frontend/             # React + TypeScript + Vite + Tailwind + MapLibre GL JS + Recharts UI
├── database/             # PostGIS init SQL & Alembic schema migrations
├── data/                 # Official Tunisia ADM1 GeoJSON (geoBoundaries), raw/processed datasets
├── infrastructure/       # Backend & Frontend Dockerfiles + Nginx reverse proxy config
├── tests/                # Pytest unit, pipeline, ML, security, and API integration tests
├── docs/                 # Architecture, data provenance, model methodology, and API docs
├── docker-compose.yml    # Full-stack PostgreSQL/PostGIS + Backend + Frontend orchestration
├── .env.example          # Environment variable template (never commit real API keys)
└── INSTALLATION.md       # Windows 11 PowerShell & Docker Desktop setup guide
```

## Quickstart (Windows 11 PowerShell)

See [INSTALLATION.md](INSTALLATION.md) for complete setup instructions, required external credentials (`NASA_FIRMS_MAP_KEY`, `CDS_API_KEY`), Docker Compose launch, and local Python/Node development commands.

## Documentation Index

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Data Sources & Provenance](docs/DATA_SOURCES.md)
- [ML Model Methodology & Risk Thresholds](docs/MODEL_METHODOLOGY.md)
- [REST API Documentation](docs/API_DOCUMENTATION.md)
- [Installation Guide (Windows 11 & Docker)](INSTALLATION.md)
