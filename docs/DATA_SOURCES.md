# PYRION — Data Sources, Provenance & Filtering Strategy

## 1. Authoritative Data Sources

### A. NASA FIRMS (Active Fire & Thermal Anomalies)
- **Source:** https://firms.modaps.eosdis.nasa.gov/
- **Sensors Supported:** VIIRS S-NPP (`VIIRS_SNPP_NRT`, `VIIRS_SNPP_SP`), VIIRS NOAA-20 (`VIIRS_NOAA20_NRT`), MODIS (`MODIS_NRT`, `MODIS_SP`).
- **Spatial Resolution:** ~375 m (VIIRS) / ~1 km (MODIS).
- **Temporal Coverage:** Near Real-Time (~3 hours latency) and standard science processing archives.
- **License:** NASA Open Data Policy (requires free registered `NASA_FIRMS_MAP_KEY`).
- **Ingestion Modes:** Live Area API sync (`GET /api/area/csv/{MAP_KEY}/{SOURCE}/{WEST,SOUTH,EAST,NORTH}/{DAYS}`) or direct CSV upload via `/api/v1/datasets/upload/firms-csv`.

### B. Copernicus ERA5 (Meteorological Reanalysis)
- **Source:** https://cds.climate.copernicus.eu/
- **Dataset:** `reanalysis-era5-single-levels` (`t2m`, `d2m`, `u10`, `v10`, `tp`, `swvl1`).
- **Spatial Resolution:** 0.25° × 0.25° (~28 km).
- **Temporal Coverage:** 1940–present (~5-day latency).
- **License:** Copernicus License (Attribution required; free via `CDS_API_KEY`).
- **Processing (`backend/app/services/era5_client.py`):** Converts Kelvin to °C, derives relative humidity via Magnus-Tetens from `t2m` and `d2m`, computes Vapor Pressure Deficit (VPD, kPa), wind speed/direction from `(u10, v10)`, precipitation in mm, and aligns NetCDF grid points spatially to regional centroids.

### C. Tunisia Administrative & Topographical Reference
- **Administrative Boundaries:** 24 Tunisian Governorates (`data/geodata/tunisia_governorates.geojson`) sourced from **geoBoundaries ADM1 (TUN)** (CC-BY 4.0) with simplified topology for interactive MapLibre rendering.
- **Topography & Vegetation:** Governorates include reference mean elevation (m), terrain slope (°), forest cover percentage, and bioclimatic zone classifications (Kroumirie-Mogods, Tunisian Dorsal, Cap Bon, Sahel, Steppe, Saharan). GeoTIFF DEM/NDVI sampling is supported via `rasterio` (`backend/app/services/geo_datasets.py`).

---

## 2. Satellite Thermal Anomaly Filtering & Negative Sampling

1. **Thermal Anomalies ≠ Confirmed Wildfires:** Raw FIRMS detections are stored with `is_confirmed_incident = False` and `observation_type = "satellite_thermal_anomaly"`.
2. **Industrial Heat & Flare Exclusion:** Detections within documented radii of persistent Tunisian industrial/hydrocarbon complexes (El Borma oilfield flares, Gabès chemical complex, Skhira terminal, Menzel Bourguiba steelworks, Djebel Oust/Enfidha cement plants) are flagged `thermal_filter_flag = "industrial_flare_suspect"` and `observation_type = "filtered_non_wildfire_thermal"`.
3. **Low-Confidence Noise Filtering:** Detections with `confidence < 35%` and `FRP < 2.5 MW` are flagged `low_confidence_thermal` and excluded from ML positive training labels.
4. **Coverage-Verified Negative Labels:** During dataset construction (`ml/pipeline.py`), negative samples (`y = 0`) are sampled **only** from region-days with verified meteorological alignment and active satellite monitoring coverage—missing satellite coverage is never treated as proof of zero fire.

---

## 3. Demonstration Mode Provenance

When external credentials are not configured, PYRION generates a deterministic dataset (`seed = 42`, `backend/app/services/demo_data.py`). Every demonstration record is tagged `data_origin = "simulated_demonstration"` across PostgreSQL/SQLite, REST API responses, generated PDF/CSV reports, and UI badges (`Simulated Demo Data`).
