"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Environment
    pyrion_env: str = Field(default="development", alias="PYRION_ENV")
    pyrion_log_level: str = Field(default="INFO", alias="PYRION_LOG_LEVEL")
    pyrion_cors_origins: str = Field(
        default="http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173",
        alias="PYRION_CORS_ORIGINS",
    )

    # Security
    pyrion_jwt_secret: str = Field(
        default="dev-only-insecure-secret-change-in-production-32chars",
        alias="PYRION_JWT_SECRET",
    )
    pyrion_jwt_algorithm: str = Field(default="HS256", alias="PYRION_JWT_ALGORITHM")
    pyrion_access_token_expire_minutes: int = Field(
        default=480, alias="PYRION_ACCESS_TOKEN_EXPIRE_MINUTES"
    )

    pyrion_bootstrap_admin_email: str = Field(
        default="admin@pyrion.local", alias="PYRION_BOOTSTRAP_ADMIN_EMAIL"
    )
    pyrion_bootstrap_admin_password: str = Field(
        default="PyrionAdmin!2026", alias="PYRION_BOOTSTRAP_ADMIN_PASSWORD"
    )
    pyrion_bootstrap_analyst_email: str = Field(
        default="analyst@pyrion.local", alias="PYRION_BOOTSTRAP_ANALYST_EMAIL"
    )
    pyrion_bootstrap_analyst_password: str = Field(
        default="PyrionAnalyst!2026", alias="PYRION_BOOTSTRAP_ANALYST_PASSWORD"
    )

    # Database
    database_url: str = Field(
        default=f"sqlite:///{(BASE_DIR / 'data' / 'pyrion.db').as_posix()}",
        alias="DATABASE_URL",
    )

    # External Data Credentials (never returned to frontend)
    nasa_firms_map_key: str = Field(default="", alias="NASA_FIRMS_MAP_KEY")
    nasa_firms_default_source: str = Field(
        default="VIIRS_SNPP_NRT", alias="NASA_FIRMS_DEFAULT_SOURCE"
    )
    nasa_firms_base_url: str = Field(
        default="https://firms.modaps.eosdis.nasa.gov/api",
        alias="NASA_FIRMS_BASE_URL",
    )

    cds_api_url: str = Field(
        default="https://cds.climate.copernicus.eu/api", alias="CDS_API_URL"
    )
    cds_api_key: str = Field(default="", alias="CDS_API_KEY")

    # Live NWP Weather Forecast Provider (Open-Meteo ECMWF/ICON/GFS)
    enable_live_forecast: bool = Field(default=True, alias="PYRION_ENABLE_LIVE_FORECAST")
    open_meteo_base_url: str = Field(
        default="https://api.open-meteo.com/v1/forecast",
        alias="OPEN_METEO_BASE_URL",
    )
    forecast_cache_ttl_sec: int = Field(default=1800, alias="PYRION_FORECAST_CACHE_TTL_SEC")

    # Risk Classification Thresholds (configurable & scientifically documented)
    threshold_low: float = Field(default=0.15, alias="PYRION_THRESHOLD_LOW")
    threshold_moderate: float = Field(default=0.35, alias="PYRION_THRESHOLD_MODERATE")
    threshold_high: float = Field(default=0.60, alias="PYRION_THRESHOLD_HIGH")
    threshold_extreme: float = Field(default=0.80, alias="PYRION_THRESHOLD_EXTREME")
    default_alert_threshold: float = Field(
        default=0.60, alias="PYRION_DEFAULT_ALERT_THRESHOLD"
    )

    # Directories
    pyrion_data_dir: str = Field(
        default=str(BASE_DIR / "data"), alias="PYRION_DATA_DIR"
    )
    pyrion_model_dir: str = Field(
        default=str(BASE_DIR / "ml" / "artifacts"), alias="PYRION_MODEL_DIR"
    )
    pyrion_reports_dir: str = Field(
        default=str(BASE_DIR / "reports_output"), alias="PYRION_REPORTS_DIR"
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.pyrion_cors_origins.split(",") if o.strip()]

    @property
    def data_path(self) -> Path:
        p = Path(self.pyrion_data_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def model_path(self) -> Path:
        p = Path(self.pyrion_model_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def reports_path(self) -> Path:
        p = Path(self.pyrion_reports_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def firms_configured(self) -> bool:
        key = self.nasa_firms_map_key.strip()
        return bool(key and len(key) >= 16 and "your_" not in key.lower())

    @property
    def cds_configured(self) -> bool:
        key = self.cds_api_key.strip()
        return bool(key and len(key) >= 10 and "your_" not in key.lower())


@lru_cache
def get_settings() -> Settings:
    return Settings()
