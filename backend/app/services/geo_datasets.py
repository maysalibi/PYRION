"""Geospatial raster (DEM, slope, NDVI) and vector dataset provenance & ingestion."""

from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import shape

from backend.app.geo.tunisia_catalog import TUNISIA_GOVERNORATES

DATASET_PROVENANCE_CATALOG: list[dict[str, str]] = [
    {
        "name": "nasa_firms",
        "display_name": "NASA FIRMS Active Fire & Thermal Anomalies",
        "provider": "NASA EOSDIS / LANCE (VIIRS S-NPP, NOAA-20, MODIS)",
        "spatial_resolution": "375 m (VIIRS) / 1 km (MODIS)",
        "temporal_coverage": "Near Real-Time (NRT, ~3h latency) & Standard Processing Archive",
        "license_info": "NASA Open Data Policy (Free with registered MAP_KEY)",
        "provenance_notes": (
            "Satellite thermal anomaly detections represent radiant heat anomalies, NOT confirmed "
            "wildfire ignitions. Agricultural burning, gas flares, and industrial kilns can trigger detections."
        ),
    },
    {
        "name": "copernicus_era5",
        "display_name": "Copernicus ERA5 Reanalysis Meteorology",
        "provider": "ECMWF / Copernicus Climate Change Service (CDS)",
        "spatial_resolution": "0.25 deg x 0.25 deg (~28 km)",
        "temporal_coverage": "1940-present (hourly single-level reanalysis, ~5-day delay)",
        "license_info": "Copernicus License (Attribution required; free via CDS API key)",
        "provenance_notes": (
            "Gridded atmospheric reanalysis combining observations and physical models. "
            "Local microclimate terrain effects in Kroumirie and Dorsal mountains may exceed 0.25 deg resolution."
        ),
    },
    {
        "name": "tunisia_dem_ndvi",
        "display_name": "Tunisia Topography, Land Cover & Vegetation Baseline",
        "provider": "Copernicus DEM (GLO-90) / ESA WorldCover / DGF Bioclimatic Reference",
        "spatial_resolution": "90 m DEM / 10 m Land Cover (aggregated per governorate & 0.25 deg grid)",
        "temporal_coverage": "Static topography; seasonal vegetation baseline",
        "license_info": "Copernicus & ESA Open License (CC-BY 4.0)",
        "provenance_notes": (
            "Elevation, slope, forest cover, and bioclimatic baseline compiled for Tunisia's 24 governorates. "
            "Supports GeoTIFF DEM/NDVI raster ingestion via Rasterio."
        ),
    },
    {
        "name": "demo_simulator",
        "display_name": "PYRION Reproducible Demonstration Dataset",
        "provider": "PYRION Internal Synthetic Baseline (Seed=42)",
        "spatial_resolution": "24 Tunisian Governorates (0.25 deg aligned)",
        "temporal_coverage": "365-day weather cycle + 2022-2026 seasonal thermal anomaly sample",
        "license_info": "MIT / Demonstration Only",
        "provenance_notes": (
            "EXPLICITLY SIMULATED DEMONSTRATION DATA used only when external API keys or uploaded "
            "archives are absent. Never presented as real satellite or meteorological observations."
        ),
    },
]


def sample_geotiff_at_points(
    tif_path: Path,
    coords: list[tuple[float, float]],
) -> list[float | None]:
    """Sample single-band GeoTIFF values at (lat, lon) coordinates using Rasterio."""
    values: list[float | None] = []
    with rasterio.open(tif_path) as src:
        band = src.read(1)
        nodata = src.nodata
        for lat, lon in coords:
            try:
                row, col = src.index(lon, lat)
                if 0 <= row < src.height and 0 <= col < src.width:
                    val = float(band[row, col])
                    if nodata is not None and np.isclose(val, nodata):
                        values.append(None)
                    else:
                        values.append(round(val, 4))
                else:
                    values.append(None)
            except Exception:
                values.append(None)
    return values


def compute_slope_degrees_from_dem(dem_grid: np.ndarray, cell_size_m: float = 90.0) -> np.ndarray:
    """Compute terrain slope (degrees) from a 2D elevation array using finite differences."""
    dz_dy, dz_dx = np.gradient(dem_grid.astype(float), cell_size_m)
    slope_rad = np.arctan(np.sqrt(dz_dx ** 2 + dz_dy ** 2))
    return np.degrees(slope_rad)


def export_regions_geojson(regions: list[Any]) -> dict[str, Any]:
    """Export Region ORM objects as a standard RFC 7946 GeoJSON FeatureCollection."""
    features = []
    for r in regions:
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "id": r.id,
                    "code": r.code,
                    "name": r.name,
                    "name_local": r.name_local,
                    "country_code": r.country_code,
                    "bioclimatic_zone": r.bioclimatic_zone,
                    "area_km2": r.area_km2,
                    "forest_cover_pct": r.forest_cover_pct,
                    "mean_elevation_m": r.mean_elevation_m,
                    "mean_slope_deg": r.mean_slope_deg,
                    "dominant_land_cover": r.dominant_land_cover,
                },
                "geometry": r.geometry_geojson,
            }
        )
    return {"type": "FeatureCollection", "features": features}
