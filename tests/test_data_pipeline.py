"""Unit tests for NASA FIRMS parser, ERA5 NetCDF ingestion, and 10-stage data pipeline."""

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from backend.app.geo.spatial_utils import validate_geojson_feature_collection
from backend.app.services.era5_client import (
    compute_relative_humidity_pct,
    compute_vpd_kpa,
    parse_era5_netcdf,
)
from backend.app.services.firms_client import classify_thermal_anomaly, parse_firms_csv
from ml.pipeline import WildfireDataPipeline


def test_firms_csv_parsing_and_industrial_flare_filtering():
    csv_sample = (
        "latitude,longitude,brightness,scan,track,acq_date,acq_time,satellite,instrument,confidence,bright_t31,frp,daynight\n"
        "36.6300,8.7500,335.4,0.4,0.4,2026-08-12,1315,N,VIIRS,h,298.1,24.5,D\n"
        "31.6835,9.1835,340.1,0.4,0.4,2026-08-12,0115,N,VIIRS,h,295.0,15.2,N\n"
        "35.1000,9.5000,305.0,0.5,0.5,2026-08-12,1200,N,VIIRS,l,290.0,1.2,D\n"
    )
    rows, errors = parse_firms_csv(csv_sample, data_origin="real_observation")
    assert errors == []
    assert len(rows) == 3

    # Kroumirie forest candidate
    assert rows[0]["observation_type"] == "satellite_thermal_anomaly"
    assert rows[0]["thermal_filter_flag"] == "valid_candidate"
    assert rows[0]["is_confirmed_incident"] is False

    # El Borma flare filtered
    assert rows[1]["observation_type"] == "filtered_non_wildfire_thermal"
    assert rows[1]["thermal_filter_flag"] == "industrial_flare_suspect"

    # Low confidence + low FRP filtered
    obs_type, flag = classify_thermal_anomaly(35.1, 9.5, 25.0, 1.2, "D")
    assert obs_type == "filtered_non_wildfire_thermal"
    assert flag == "low_confidence_thermal"


def test_era5_netcdf_ingestion_and_alignment(tmp_path: Path):
    lats = np.array([36.0, 36.5, 37.0])
    lons = np.array([8.5, 9.0, 9.5])
    times = pd.date_range("2026-07-01", periods=3, freq="D")

    ds = xr.Dataset(
        {
            "t2m": (("time", "latitude", "longitude"), np.full((3, 3, 3), 305.15)),  # 32 C
            "d2m": (("time", "latitude", "longitude"), np.full((3, 3, 3), 287.15)),  # 14 C
            "u10": (("time", "latitude", "longitude"), np.full((3, 3, 3), 3.0)),
            "v10": (("time", "latitude", "longitude"), np.full((3, 3, 3), 4.0)),
            "tp": (("time", "latitude", "longitude"), np.full((3, 3, 3), 0.001)),  # 1 mm
            "swvl1": (("time", "latitude", "longitude"), np.full((3, 3, 3), 0.14)),
        },
        coords={"time": times, "latitude": lats, "longitude": lons},
    )
    nc_file = tmp_path / "era5_test.nc"
    ds.to_netcdf(nc_file, engine="scipy")

    class MockRegion:
        id = 1
        code = "TN-32"
        centroid_lat = 36.63
        centroid_lon = 8.75
        forest_cover_pct = 38.6

    records, errors = parse_era5_netcdf(nc_file, [MockRegion()], data_origin="user_upload")
    assert errors == []
    assert len(records) == 3
    assert abs(records[0]["temperature_c"] - 32.0) < 0.05
    assert abs(records[0]["wind_speed_ms"] - 5.0) < 0.05
    assert 25.0 < records[0]["relative_humidity_pct"] < 40.0
    assert compute_vpd_kpa(32.0, compute_relative_humidity_pct(32.0, 14.0)) > 2.5


def test_pipeline_leakage_protection_and_quality_report():
    dates = pd.date_range("2026-01-01", periods=40, freq="D", tz="UTC")
    regions_df = pd.DataFrame(
        [
            {
                "id": 1,
                "code": "TN-32",
                "name": "Jendouba",
                "bioclimatic_zone": "Humid Kroumirie",
                "centroid_lat": 36.63,
                "centroid_lon": 8.75,
                "forest_cover_pct": 38.6,
                "mean_elevation_m": 445.0,
                "mean_slope_deg": 15.6,
            }
        ]
    )
    weather_rows = []
    for d in dates:
        weather_rows.append(
            {
                "region_id": 1,
                "grid_lat": 36.63,
                "grid_lon": 8.75,
                "observed_at": d,
                "temperature_c": 31.0,
                "relative_humidity_pct": 32.0,
                "wind_speed_ms": 5.2,
                "wind_direction_deg": 210.0,
                "precipitation_mm": 0.0,
                "precip_7d_mm": 0.0,
                "precip_30d_mm": 5.0,
                "soil_moisture_m3m3": 0.14,
                "ndvi": 0.42,
                "vpd_kpa": 3.0,
                "drought_index": 62.0,
                "data_origin": "simulated_demonstration",
            }
        )
    # Add 1 out-of-bounds rejected row
    bad_row = dict(weather_rows[0])
    bad_row["temperature_c"] = 99.0
    weather_rows.append(bad_row)

    fire_df = pd.DataFrame(
        [
            {
                "region_id": 1,
                "latitude": 36.63,
                "longitude": 8.75,
                "acq_datetime": datetime(2026, 1, 15, 13, 0, tzinfo=timezone.utc),
                "satellite": "N",
                "frp": 18.0,
                "observation_type": "satellite_thermal_anomaly",
                "data_origin": "simulated_demonstration",
            },
            {
                "region_id": 1,
                "latitude": 36.63,
                "longitude": 8.75,
                "acq_datetime": datetime(2026, 2, 2, 13, 0, tzinfo=timezone.utc),
                "satellite": "N",
                "frp": 21.0,
                "observation_type": "satellite_thermal_anomaly",
                "data_origin": "simulated_demonstration",
            },
            # Filtered non-wildfire anomaly must be excluded from labels
            {
                "region_id": 1,
                "latitude": 36.63,
                "longitude": 8.75,
                "acq_datetime": datetime(2026, 1, 20, 1, 0, tzinfo=timezone.utc),
                "satellite": "N",
                "frp": 14.0,
                "observation_type": "filtered_non_wildfire_thermal",
                "data_origin": "simulated_demonstration",
            },
        ]
    )

    pipeline = WildfireDataPipeline(horizon_hours=48)
    train_df, cal_df, test_df, report = pipeline.run_splits(pd.DataFrame(weather_rows), fire_df, regions_df)
    assert report.rejected_weather_rows == 1
    assert report.filtered_non_wildfire_anomalies == 1
    assert report.embargo_days == 2
    assert train_df["obs_dt"].max() < test_df["obs_dt"].min()
    # Embargo gap of >= 2 days between train and test when cal is merged or between cal & test
    gap_days = (test_df["obs_dt"].min() - (cal_df["obs_dt"].max() if not cal_df.empty else train_df["obs_dt"].max())).days
    assert gap_days >= 2


def test_geojson_validation():
    valid_gj = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"code": "TN-TEST", "name": "Test"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[8.5, 36.5], [8.8, 36.5], [8.8, 36.8], [8.5, 36.8], [8.5, 36.5]]],
                },
            }
        ],
    }
    ok, _ = validate_geojson_feature_collection(valid_gj)
    assert ok is True
    bad_ok, _ = validate_geojson_feature_collection({"type": "Invalid"})
    assert bad_ok is False
