"""Pydantic v2 request and response schemas for PYRION API."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=4, max_length=128)


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PredictionRunRequest(BaseModel):
    region_id: int = Field(..., ge=1)
    horizon_hours: Literal[24, 48, 72] = 24
    mode: Literal["live_forecast", "scenario_replay"] = "live_forecast"
    latitude: Optional[float] = Field(default=None, ge=29.0, le=39.0)
    longitude: Optional[float] = Field(default=None, ge=6.0, le=13.0)
    temperature_override_c: Optional[float] = Field(default=None, ge=-10.0, le=55.0)
    humidity_override_pct: Optional[float] = Field(default=None, ge=1.0, le=100.0)
    wind_speed_override_ms: Optional[float] = Field(default=None, ge=0.0, le=60.0)


class AlertRuleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=128)
    probability_threshold: Optional[float] = Field(default=None, ge=0.05, le=0.99)
    min_severity: Optional[Literal["Moderate", "High", "Extreme"]] = None
    is_enabled: Optional[bool] = None
    notify_in_app: Optional[bool] = None


class AlertAcknowledgeRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=500)
    status: Literal["acknowledged", "resolved"] = "acknowledged"


class NotificationPreferenceUpdate(BaseModel):
    in_app_enabled: bool = True
    min_severity: Literal["Moderate", "High", "Extreme"] = "High"
    digest_frequency: Literal["immediate", "daily", "weekly"] = "immediate"


class ReportGenerateRequest(BaseModel):
    title: Optional[str] = Field(default=None, max_length=200)
    region_id: Optional[int] = Field(default=None, ge=1)
    period_start: str = Field(..., min_length=8, max_length=32)
    period_end: str = Field(..., min_length=8, max_length=32)
    horizon_hours: Literal[24, 48, 72] = 24
    format: Literal["pdf", "csv"] = "pdf"


class FirmsSyncRequest(BaseModel):
    day_range: int = Field(default=5, ge=1, le=10)
    source: str = Field(default="VIIRS_SNPP_NRT", max_length=64)


class TrainModelsRequest(BaseModel):
    horizons: list[Literal[24, 48, 72]] = Field(default=[24, 48, 72])


class GeoJsonImportRequest(BaseModel):
    geojson: dict[str, Any]
    country_code: str = Field(default="TUN", min_length=2, max_length=8)
    bioclimatic_zone: str = Field(default="Custom Imported Zone", max_length=64)
