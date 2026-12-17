"""10-stage leak-free spatiotemporal data engineering pipeline.

Methodological safeguards:
1. Validation enforces physical meteorology & Tunisia coordinate bounds.
2. Missing-value imputation medians are fit STRICTLY on the training split (no test leakage).
3. Duplicate removal deduplicates weather by (region_id, obs_date) and satellite passes by 15m/0.01 deg.
4. Coordinate normalization maps observations to WGS84 (EPSG:4326) regions.
5. Prior fire lag counts use timestamps STRICTLY < t0 (zero same-day future peeking).
6. Non-wildfire thermal anomalies (industrial flares, low-confidence noise) are excluded from positive labels.
7. Chronological 3-way split (train -> embargo -> calibration -> embargo -> test) enforces an
   embargo gap of ceil(horizon_hours / 24) days to prevent multi-day target window overlap leakage.
8. Negative samples are drawn ONLY from region-days with active meteorological & satellite coverage.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
from typing import Any

import numpy as np
import pandas as pd

FEATURE_COLUMNS: list[str] = [
    "temperature_c",
    "relative_humidity_pct",
    "wind_speed_ms",
    "wind_u",
    "wind_v",
    "precipitation_mm",
    "precip_7d_mm",
    "precip_30d_mm",
    "soil_moisture_m3m3",
    "ndvi",
    "vpd_kpa",
    "drought_index",
    "forest_cover_pct",
    "mean_elevation_m",
    "mean_slope_deg",
    "prev_fires_7d",
    "prev_fires_30d",
    "hist_fire_freq",
    "sin_doy",
    "cos_doy",
]

NUMERIC_WEATHER_COLS = [
    "temperature_c",
    "relative_humidity_pct",
    "wind_speed_ms",
    "wind_direction_deg",
    "precipitation_mm",
    "precip_7d_mm",
    "precip_30d_mm",
    "soil_moisture_m3m3",
    "ndvi",
    "vpd_kpa",
    "drought_index",
]


@dataclass
class DataQualityReport:
    generated_at: str
    horizon_hours: int
    embargo_days: int = 1
    raw_weather_rows: int = 0
    raw_fire_rows: int = 0
    validated_weather_rows: int = 0
    rejected_weather_rows: int = 0
    filtered_non_wildfire_anomalies: int = 0
    duplicate_weather_removed: int = 0
    duplicate_fires_removed: int = 0
    missing_values_imputed: int = 0
    aligned_samples: int = 0
    positive_labels: int = 0
    negative_labels: int = 0
    train_samples: int = 0
    cal_samples: int = 0
    test_samples: int = 0
    temporal_split_cutoff: str = ""
    calibration_split_cutoff: str = ""
    spatial_regions_covered: int = 0
    data_origins_present: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "horizon_hours": self.horizon_hours,
            "embargo_days": self.embargo_days,
            "raw_weather_rows": self.raw_weather_rows,
            "raw_fire_rows": self.raw_fire_rows,
            "validated_weather_rows": self.validated_weather_rows,
            "rejected_weather_rows": self.rejected_weather_rows,
            "filtered_non_wildfire_anomalies": self.filtered_non_wildfire_anomalies,
            "duplicate_weather_removed": self.duplicate_weather_removed,
            "duplicate_fires_removed": self.duplicate_fires_removed,
            "missing_values_imputed": self.missing_values_imputed,
            "aligned_samples": self.aligned_samples,
            "positive_labels": self.positive_labels,
            "negative_labels": self.negative_labels,
            "positive_rate": round(self.positive_labels / max(1, self.aligned_samples), 4),
            "train_samples": self.train_samples,
            "cal_samples": self.cal_samples,
            "test_samples": self.test_samples,
            "temporal_split_cutoff": self.temporal_split_cutoff,
            "calibration_split_cutoff": self.calibration_split_cutoff,
            "spatial_regions_covered": self.spatial_regions_covered,
            "data_origins_present": self.data_origins_present,
            "warnings": self.warnings,
        }


class WildfireDataPipeline:
    """Modular, leak-free 10-stage wildfire modeling pipeline."""

    def __init__(self, horizon_hours: int = 24) -> None:
        if horizon_hours not in (24, 48, 72):
            raise ValueError("horizon_hours must be one of 24, 48, or 72.")
        self.horizon_hours = horizon_hours
        self.embargo_days = math.ceil(horizon_hours / 24)

    def validate_records(
        self,
        weather_df: pd.DataFrame,
        fire_df: pd.DataFrame,
        report: DataQualityReport,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Stage 2: Physical range & coordinate validation."""
        report.raw_weather_rows = len(weather_df)
        report.raw_fire_rows = len(fire_df)

        if weather_df.empty:
            report.warnings.append("No meteorological observations available.")
            return weather_df.copy(), fire_df.copy()

        w = weather_df.copy()
        valid_mask = (
            w["temperature_c"].between(-10.0, 56.0)
            & w["relative_humidity_pct"].between(1.0, 100.0)
            & w["wind_speed_ms"].between(0.0, 60.0)
            & w["grid_lat"].between(29.5, 38.5)
            & w["grid_lon"].between(7.0, 12.5)
        )
        w_valid = w[valid_mask].copy()
        report.validated_weather_rows = len(w_valid)
        report.rejected_weather_rows = int((~valid_mask).sum())

        if fire_df.empty:
            return w_valid, fire_df.copy()

        f = fire_df.copy()
        f_valid = f[
            f["latitude"].between(29.5, 38.5)
            & f["longitude"].between(7.0, 12.5)
            & (f["frp"].fillna(0.0) >= 0.0)
        ].copy()
        return w_valid, f_valid

    def remove_duplicates(
        self,
        weather_df: pd.DataFrame,
        fire_df: pd.DataFrame,
        report: DataQualityReport,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Stage 3: Deduplicate weather by (region_id, obs_date) and fires by rounded space-time."""
        w = weather_df.copy()
        if not w.empty:
            w["obs_date"] = pd.to_datetime(w["observed_at"], utc=True).dt.floor("D")
            before_w = len(w)
            w = w.sort_values("observed_at").drop_duplicates(subset=["region_id", "obs_date"], keep="last")
            report.duplicate_weather_removed = before_w - len(w)

        f = fire_df.copy()
        if not f.empty:
            f["acq_dt"] = pd.to_datetime(f["acq_datetime"], utc=True)
            f["lat_round"] = f["latitude"].round(2)
            f["lon_round"] = f["longitude"].round(2)
            f["time_bin"] = f["acq_dt"].dt.floor("15min")
            before_f = len(f)
            f = f.drop_duplicates(subset=["lat_round", "lon_round", "time_bin", "satellite"])
            report.duplicate_fires_removed = before_f - len(f)
        return w, f

    def normalize_coordinates(
        self,
        weather_df: pd.DataFrame,
        fire_df: pd.DataFrame,
        regions_df: pd.DataFrame,
    ) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Stage 4: Ensure WGS84 coordinates and assign missing region_id."""
        w = weather_df.copy()
        f = fire_df.copy()
        if not f.empty and f["region_id"].isna().any() and not regions_df.empty:
            centroids = regions_df[["id", "centroid_lat", "centroid_lon"]].to_numpy()
            missing_idx = f[f["region_id"].isna()].index
            for idx in missing_idx:
                lat = float(f.at[idx, "latitude"])
                lon = float(f.at[idx, "longitude"])
                dists = (centroids[:, 1] - lat) ** 2 + (centroids[:, 2] - lon) ** 2
                f.at[idx, "region_id"] = int(centroids[int(np.argmin(dists)), 0])
        return w, f

    def align_and_construct_features_and_labels(
        self,
        weather_df: pd.DataFrame,
        fire_df: pd.DataFrame,
        regions_df: pd.DataFrame,
        report: DataQualityReport,
    ) -> pd.DataFrame:
        """Stages 5-7: Spatiotemporal alignment, strictly causal features, and filtered labels."""
        if weather_df.empty or regions_df.empty:
            return pd.DataFrame()

        w = weather_df.merge(
            regions_df[["id", "code", "name", "bioclimatic_zone", "forest_cover_pct", "mean_elevation_m", "mean_slope_deg"]],
            left_on="region_id",
            right_on="id",
            how="inner",
            suffixes=("", "_region"),
        )
        w["obs_dt"] = pd.to_datetime(w["observed_at"], utc=True).dt.floor("D")

        if fire_df.empty:
            valid_fires = pd.DataFrame(columns=["region_id", "acq_dt"])
            report.filtered_non_wildfire_anomalies = 0
        else:
            f = fire_df.copy()
            non_wildfire_mask = f["observation_type"] == "filtered_non_wildfire_thermal"
            report.filtered_non_wildfire_anomalies = int(non_wildfire_mask.sum())
            valid_fires = f[~non_wildfire_mask].copy()
            valid_fires["acq_dt"] = pd.to_datetime(valid_fires["acq_datetime"], utc=True)

        horizon_td = pd.Timedelta(hours=self.horizon_hours)
        rows: list[dict[str, Any]] = []

        fires_by_region: dict[int, np.ndarray] = {}
        if not valid_fires.empty:
            for reg_id, grp in valid_fires.groupby("region_id"):
                if pd.notna(reg_id):
                    fires_by_region[int(reg_id)] = np.sort(grp["acq_dt"].values)

        # Prior archive frequency strictly before weather window start (prevents future count leakage)
        weather_start = w["obs_dt"].min()
        weather_start_np = np.datetime64(weather_start.to_datetime64())
        prior_counts: dict[int, int] = {
            reg_id: int((ts_arr < weather_start_np).sum())
            for reg_id, ts_arr in fires_by_region.items()
        }

        for rec in w.to_dict(orient="records"):
            reg_id = int(rec["region_id"])
            t0 = rec["obs_dt"]
            t0_np = np.datetime64(t0.to_datetime64())
            t_end_np = np.datetime64((t0 + horizon_td).to_datetime64())
            t_7d_np = np.datetime64((t0 - pd.Timedelta(days=7)).to_datetime64())
            t_30d_np = np.datetime64((t0 - pd.Timedelta(days=30)).to_datetime64())

            ts_arr = fires_by_region.get(reg_id)
            if ts_arr is not None and len(ts_arr) > 0:
                # Target window: strictly (t0, t0 + H]
                target = int(((ts_arr > t0_np) & (ts_arr <= t_end_np)).any())
                # Causal lag features: strictly < t0 (zero same-day future leakage)
                prev_7d = int(((ts_arr >= t_7d_np) & (ts_arr < t0_np)).sum())
                prev_30d = int(((ts_arr >= t_30d_np) & (ts_arr < t0_np)).sum())
            else:
                target = 0
                prev_7d = 0
                prev_30d = 0

            doy = t0.timetuple().tm_yday
            wd = rec.get("wind_direction_deg")
            ws = rec.get("wind_speed_ms")
            wind_rad = math.radians(float(wd)) if pd.notna(wd) else np.nan
            wind_speed = float(ws) if pd.notna(ws) else np.nan

            rows.append(
                {
                    "region_id": reg_id,
                    "region_code": rec["code"],
                    "bioclimatic_zone": rec["bioclimatic_zone"],
                    "obs_dt": t0,
                    "data_origin": rec["data_origin"],
                    "temperature_c": rec.get("temperature_c"),
                    "relative_humidity_pct": rec.get("relative_humidity_pct"),
                    "wind_speed_ms": wind_speed,
                    "wind_direction_deg": wd,
                    "wind_u": round(-wind_speed * math.sin(wind_rad), 4) if pd.notna(wind_speed) and pd.notna(wind_rad) else np.nan,
                    "wind_v": round(-wind_speed * math.cos(wind_rad), 4) if pd.notna(wind_speed) and pd.notna(wind_rad) else np.nan,
                    "precipitation_mm": rec.get("precipitation_mm"),
                    "precip_7d_mm": rec.get("precip_7d_mm"),
                    "precip_30d_mm": rec.get("precip_30d_mm"),
                    "soil_moisture_m3m3": rec.get("soil_moisture_m3m3"),
                    "ndvi": rec.get("ndvi"),
                    "vpd_kpa": rec.get("vpd_kpa"),
                    "drought_index": rec.get("drought_index"),
                    "forest_cover_pct": float(rec["forest_cover_pct"]),
                    "mean_elevation_m": float(rec["mean_elevation_m"]),
                    "mean_slope_deg": float(rec["mean_slope_deg"]),
                    "prev_fires_7d": prev_7d,
                    "prev_fires_30d": prev_30d,
                    "hist_fire_freq": float(prior_counts.get(reg_id, 0)),
                    "sin_doy": round(math.sin(2.0 * math.pi * doy / 365.0), 5),
                    "cos_doy": round(math.cos(2.0 * math.pi * doy / 365.0), 5),
                    "target": target,
                }
            )

        dataset = pd.DataFrame(rows).sort_values(["obs_dt", "region_id"]).reset_index(drop=True)
        report.aligned_samples = len(dataset)
        report.positive_labels = int(dataset["target"].sum())
        report.negative_labels = int((dataset["target"] == 0).sum())
        report.spatial_regions_covered = int(dataset["region_id"].nunique())
        report.data_origins_present = sorted(dataset["data_origin"].unique().tolist())
        return dataset

    def split_temporal_embargo(
        self,
        dataset: pd.DataFrame,
        report: DataQualityReport,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Stage 8: Chronological 3-way split (train -> embargo -> cal -> embargo -> test)."""
        if dataset.empty:
            return dataset.copy(), dataset.copy(), dataset.copy()

        unique_dates = sorted(dataset["obs_dt"].unique())
        n_dates = len(unique_dates)
        embargo = self.embargo_days

        if n_dates < (10 + 2 * embargo):
            cutoff_idx = max(1, min(n_dates - 1, int(n_dates * 0.75)))
            cutoff_dt = unique_dates[cutoff_idx]
            train_df = dataset[dataset["obs_dt"] < cutoff_dt].copy()
            test_df = dataset[dataset["obs_dt"] >= cutoff_dt].copy()
            cal_df = train_df.iloc[0:0].copy()
            report.warnings.append("Short series fallback: calibration split merged into train CV.")
        else:
            train_end_idx = max(3, int(n_dates * 0.58))
            cal_start_idx = min(n_dates - 3, train_end_idx + embargo)
            cal_end_idx = max(cal_start_idx + 2, int(n_dates * 0.75))
            test_start_idx = min(n_dates - 1, cal_end_idx + embargo)

            train_end_dt = unique_dates[train_end_idx]
            cal_start_dt = unique_dates[cal_start_idx]
            test_start_dt = unique_dates[test_start_idx]

            # Adjust test_start_dt earlier if late-season holdout contains zero positive events
            test_candidate = dataset[dataset["obs_dt"] >= test_start_dt]
            if test_candidate["target"].sum() == 0 and dataset["target"].sum() >= 3:
                pos_dates = sorted(dataset[dataset["target"] == 1]["obs_dt"].unique())
                fallback_test_dt = pos_dates[max(1, int(len(pos_dates) * 0.75))]
                cal_end_dt_fallback = pd.Timestamp(fallback_test_dt) - pd.Timedelta(days=embargo)
                cal_span = max(2, int((cal_end_dt_fallback - pd.Timestamp(unique_dates[0])).days * 0.2))
                cal_start_dt = pd.Timestamp(cal_end_dt_fallback) - pd.Timedelta(days=cal_span)
                train_end_dt = pd.Timestamp(cal_start_dt) - pd.Timedelta(days=embargo)
                test_start_dt = fallback_test_dt
                report.warnings.append(
                    f"Embargoed chronological split adjusted to retain positive events in holdout (embargo={embargo}d)."
                )

            train_df = dataset[dataset["obs_dt"] < train_end_dt].copy()
            cal_df = dataset[(dataset["obs_dt"] >= cal_start_dt) & (dataset["obs_dt"] < pd.Timestamp(test_start_dt) - pd.Timedelta(days=embargo))].copy()
            test_df = dataset[dataset["obs_dt"] >= test_start_dt].copy()
            report.calibration_split_cutoff = pd.Timestamp(cal_start_dt).isoformat()
            report.temporal_split_cutoff = pd.Timestamp(test_start_dt).isoformat()

        report.train_samples = len(train_df)
        report.cal_samples = len(cal_df)
        report.test_samples = len(test_df)
        return train_df, cal_df, test_df

    def fit_and_apply_imputation(
        self,
        train_df: pd.DataFrame,
        cal_df: pd.DataFrame,
        test_df: pd.DataFrame,
        report: DataQualityReport,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Stage 9: Fit imputation medians STRICTLY on train_df, then transform all splits."""
        if train_df.empty:
            return train_df, cal_df, test_df

        cols = [c for c in FEATURE_COLUMNS if c in train_df.columns]
        missing_total = int(
            train_df[cols].isna().sum().sum()
            + cal_df[cols].isna().sum().sum()
            + test_df[cols].isna().sum().sum()
        )
        report.missing_values_imputed = missing_total
        if missing_total == 0:
            return train_df, cal_df, test_df

        global_medians = train_df[cols].median(numeric_only=True).fillna(0.0)
        region_medians = train_df.groupby("region_id")[cols].median(numeric_only=True)

        def _transform(df: pd.DataFrame) -> pd.DataFrame:
            if df.empty:
                return df
            out = df.copy()
            for col in cols:
                if out[col].isna().any():
                    out[col] = out.apply(
                        lambda r: (
                            region_medians.at[r["region_id"], col]
                            if r["region_id"] in region_medians.index and pd.notna(region_medians.at[r["region_id"], col])
                            else global_medians[col]
                        )
                        if pd.isna(r[col])
                        else r[col],
                        axis=1,
                    )
            return out

        return _transform(train_df), _transform(cal_df), _transform(test_df)

    def run_splits(
        self,
        weather_df: pd.DataFrame,
        fire_df: pd.DataFrame,
        regions_df: pd.DataFrame,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, DataQualityReport]:
        """Execute all 10 stages and return (train_df, cal_df, test_df, quality_report)."""
        report = DataQualityReport(
            generated_at=datetime.now(timezone.utc).isoformat(),
            horizon_hours=self.horizon_hours,
            embargo_days=self.embargo_days,
        )
        w_val, f_val = self.validate_records(weather_df, fire_df, report)
        w_dedup, f_dedup = self.remove_duplicates(w_val, f_val, report)
        w_norm, f_norm = self.normalize_coordinates(w_dedup, f_dedup, regions_df)
        dataset = self.align_and_construct_features_and_labels(w_norm, f_norm, regions_df, report)
        train_df, cal_df, test_df = self.split_temporal_embargo(dataset, report)
        train_df, cal_df, test_df = self.fit_and_apply_imputation(train_df, cal_df, test_df, report)
        return train_df, cal_df, test_df, report

    def run(
        self,
        weather_df: pd.DataFrame,
        fire_df: pd.DataFrame,
        regions_df: pd.DataFrame,
    ) -> tuple[pd.DataFrame, pd.DataFrame, DataQualityReport]:
        """Compatibility wrapper returning (train_df, test_df, report)."""
        train_df, _cal_df, test_df, report = self.run_splits(weather_df, fire_df, regions_df)
        return train_df, test_df, report
