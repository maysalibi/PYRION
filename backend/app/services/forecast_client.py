"""Genuine Numerical Weather Prediction (NWP) forecast client via Open-Meteo.

Distinguishes strictly between:
- Historical ERA5 reanalysis (past atmospheric state, ~5-day lag; NEVER a future forecast)
- Live NWP forecasts (Open-Meteo multi-model ECMWF/ICON/GFS hourly predictions up to 96h)

If live forecasting is disabled or unreachable, raises ForecastUnavailableError rather than
substituting stale historical reanalysis as a future forecast.
"""

from datetime import datetime, timedelta, timezone
import time
from typing import Any

import httpx
from loguru import logger

from backend.app.core.config import get_settings
from backend.app.services.era5_client import compute_vpd_kpa


class ForecastUnavailableError(RuntimeError):
    """Raised when live NWP forecast data cannot be obtained or is disabled."""


class OpenMeteoForecastClient:
    """Fetches and caches genuine hourly NWP forecasts for monitored regions."""

    def __init__(self) -> None:
        # Cache keyed by (horizon_hours) -> (fetched_epoch, {region_id: forecast_dict})
        self._batch_cache: dict[int, tuple[float, dict[int, dict[str, Any]]]] = {}
        self._last_error: str | None = None
        self._last_fetched_at: datetime | None = None

    def status_summary(self) -> dict[str, Any]:
        settings = get_settings()
        return {
            "provider": "open_meteo_nwp",
            "display_name": "Open-Meteo NWP Forecast (ECMWF / ICON / GFS)",
            "enabled": settings.enable_live_forecast,
            "base_url": settings.open_meteo_base_url,
            "last_fetched_at": self._last_fetched_at.isoformat() if self._last_fetched_at else None,
            "last_error": self._last_error,
            "cached_horizons": sorted(self._batch_cache.keys()),
        }

    def clear_cache(self) -> None:
        self._batch_cache.clear()

    def _aggregate_region_horizon(
        self,
        hourly: dict[str, list[Any]],
        horizon_hours: int,
        region: Any,
        antecedent_weather: Any | None,
    ) -> dict[str, Any]:
        times = hourly.get("time") or []
        if not times:
            raise ForecastUnavailableError("Open-Meteo response contained empty hourly timestamps.")

        now = datetime.now(timezone.utc)
        target_end = now + timedelta(hours=horizon_hours)

        indices: list[int] = []
        for idx, t_str in enumerate(times):
            dt = datetime.fromisoformat(str(t_str)).replace(tzinfo=timezone.utc)
            if now - timedelta(hours=1) <= dt <= target_end:
                indices.append(idx)

        if not indices:
            indices = list(range(min(horizon_hours, len(times))))

        def _vals(key: str, default: float) -> list[float]:
            arr = hourly.get(key) or []
            out = []
            for i in indices:
                if i < len(arr) and arr[i] is not None:
                    out.append(float(arr[i]))
            return out if out else [default]

        temps = _vals("temperature_2m", 20.0)
        rhs = _vals("relative_humidity_2m", 50.0)
        dews = _vals("dew_point_2m", 10.0)
        winds_kmh = _vals("wind_speed_10m", 12.0)
        wind_dirs = _vals("wind_direction_10m", 270.0)
        precips = _vals("precipitation", 0.0)
        soils = _vals("soil_moisture_0_to_7cm", 0.18)

        # Fire-weather exposure across horizon: daytime peak temp / low RH + mean wind
        temp_c = round(float(max(temps) * 0.4 + (sum(temps) / len(temps)) * 0.6), 2)
        rh_pct = round(max(1.0, min(100.0, float(min(rhs) * 0.35 + (sum(rhs) / len(rhs)) * 0.65))), 2)
        dew_c = round(sum(dews) / len(dews), 2)
        # Open-Meteo wind_speed_10m default unit is km/h -> convert to m/s
        wind_ms = round((sum(winds_kmh) / len(winds_kmh)) / 3.6, 2)
        wind_dir = round(sum(wind_dirs) / len(wind_dirs), 1)
        precip_total = round(sum(precips), 2)
        soil_m3m3 = round(max(0.01, min(0.60, sum(soils) / len(soils))), 4)

        vpd = compute_vpd_kpa(temp_c, rh_pct)

        # Antecedent 7d/30d rain & NDVI from latest historical observation when available
        precip_7d = float(getattr(antecedent_weather, "precip_7d_mm", 0.0) or 0.0) + precip_total
        precip_30d = float(getattr(antecedent_weather, "precip_30d_mm", 0.0) or 0.0) + precip_total
        ndvi = float(
            getattr(antecedent_weather, "ndvi", None)
            or min(0.75, 0.14 + (region.forest_cover_pct / 100.0) * 0.85)
        )
        drought_idx = round(
            min(
                99.0,
                max(2.0, (vpd * 12.5) + (1.0 - soil_m3m3 / 0.45) * 42.0 + max(0.0, 30.0 - precip_30d) * 0.45),
            ),
            2,
        )

        return {
            "observed_at": now,
            "forecast_valid_until": target_end,
            "temperature_c": temp_c,
            "dewpoint_c": dew_c,
            "relative_humidity_pct": rh_pct,
            "wind_speed_ms": wind_ms,
            "wind_direction_deg": wind_dir,
            "precipitation_mm": round(precip_total / max(1.0, horizon_hours / 24.0), 2),
            "precip_7d_mm": round(precip_7d, 2),
            "precip_30d_mm": round(precip_30d, 2),
            "soil_moisture_m3m3": soil_m3m3,
            "ndvi": round(ndvi, 3),
            "vpd_kpa": vpd,
            "drought_index": drought_idx,
            "source_name": "open_meteo_nwp",
            "weather_basis": "live_nwp_forecast",
            "data_origin": "real_forecast",
        }

    def fetch_batch_forecasts(
        self,
        regions: list[Any],
        horizon_hours: int,
        antecedent_by_region: dict[int, Any] | None = None,
    ) -> dict[int, dict[str, Any]]:
        """Fetch live hourly NWP forecasts for all regions in a single batched Open-Meteo request."""
        settings = get_settings()
        if not settings.enable_live_forecast:
            raise ForecastUnavailableError(
                "Live NWP forecasting is disabled (PYRION_ENABLE_LIVE_FORECAST=false). "
                "Future predictions are disabled rather than substituting historical ERA5 reanalysis."
            )

        now_epoch = time.time()
        cached = self._batch_cache.get(horizon_hours)
        if cached and (now_epoch - cached[0]) < settings.forecast_cache_ttl_sec:
            if all(r.id in cached[1] for r in regions):
                return cached[1]

        if not regions:
            return {}

        lats = ",".join(f"{r.centroid_lat:.4f}" for r in regions)
        lons = ",".join(f"{r.centroid_lon:.4f}" for r in regions)
        params = {
            "latitude": lats,
            "longitude": lons,
            "hourly": (
                "temperature_2m,relative_humidity_2m,dew_point_2m,"
                "precipitation,wind_speed_10m,wind_direction_10m,soil_moisture_0_to_7cm"
            ),
            "forecast_days": 4,
            "timezone": "UTC",
        }

        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.get(settings.open_meteo_base_url, params=params)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            self._last_error = str(exc)
            logger.warning("Open-Meteo NWP forecast fetch failed: {}", exc)
            raise ForecastUnavailableError(
                f"Live NWP forecast provider ({settings.open_meteo_base_url}) is unreachable: {exc}. "
                "Future risk forecasts are disabled; historical ERA5 reanalysis is NOT substituted as a forecast."
            ) from exc

        # Single location returns dict; multiple locations return list[dict]
        items = payload if isinstance(payload, list) else [payload]
        if len(items) != len(regions):
            raise ForecastUnavailableError(
                f"Unexpected Open-Meteo batch response count ({len(items)} vs {len(regions)} regions)."
            )

        ant_map = antecedent_by_region or {}
        result: dict[int, dict[str, Any]] = {}
        for region, item in zip(regions, items):
            hourly = item.get("hourly") or {}
            result[region.id] = self._aggregate_region_horizon(
                hourly=hourly,
                horizon_hours=horizon_hours,
                region=region,
                antecedent_weather=ant_map.get(region.id),
            )

        self._last_error = None
        self._last_fetched_at = datetime.now(timezone.utc)
        self._batch_cache[horizon_hours] = (now_epoch, result)
        return result


forecast_client = OpenMeteoForecastClient()
