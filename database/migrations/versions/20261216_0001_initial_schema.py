"""Initial PYRION schema with PostGIS spatial support.

Revision ID: 20261216_0001
Revises:
Create Date: 2026-12-16 21:48:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261216_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_postgres = bind.dialect.name == "postgresql"

    if is_postgres:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="viewer"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("actor_email", sa.String(255), nullable=True),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(128), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])

    op.create_table(
        "regions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(32), nullable=False, unique=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("name_local", sa.String(128), nullable=True),
        sa.Column("country_code", sa.String(8), nullable=False, server_default="TUN"),
        sa.Column("region_type", sa.String(32), nullable=False, server_default="governorate"),
        sa.Column("bioclimatic_zone", sa.String(64), nullable=False),
        sa.Column("centroid_lat", sa.Float(), nullable=False),
        sa.Column("centroid_lon", sa.Float(), nullable=False),
        sa.Column("area_km2", sa.Float(), nullable=False),
        sa.Column("forest_cover_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mean_elevation_m", sa.Float(), nullable=False, server_default="0"),
        sa.Column("mean_slope_deg", sa.Float(), nullable=False, server_default="0"),
        sa.Column("dominant_land_cover", sa.String(64), nullable=False),
        sa.Column("geometry_geojson", sa.JSON(), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_regions_code", "regions", ["code"])
    op.create_index("ix_regions_name", "regions", ["name"])
    op.create_index("ix_regions_country_code", "regions", ["country_code"])

    op.create_table(
        "data_sources",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("display_name", sa.String(128), nullable=False),
        sa.Column("provider", sa.String(128), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("last_sync_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("spatial_resolution", sa.String(64), nullable=False),
        sa.Column("temporal_coverage", sa.String(128), nullable=False),
        sa.Column("license_info", sa.String(255), nullable=False),
        sa.Column("provenance_notes", sa.Text(), nullable=False),
        sa.Column("config_summary", sa.JSON(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_name", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("data_origin", sa.String(64), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_fetched", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_rejected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quality_report_json", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
    )
    op.create_index("ix_ingestion_runs_source", "ingestion_runs", ["source_name"])

    op.create_table(
        "fire_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("external_id", sa.String(128), nullable=False, unique=True),
        sa.Column("region_id", sa.Integer(), sa.ForeignKey("regions.id"), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("acq_date", sa.String(16), nullable=False),
        sa.Column("acq_time", sa.String(8), nullable=False),
        sa.Column("acq_datetime", sa.DateTime(timezone=True), nullable=False),
        sa.Column("satellite", sa.String(32), nullable=False),
        sa.Column("instrument", sa.String(32), nullable=False),
        sa.Column("confidence", sa.String(16), nullable=False),
        sa.Column("confidence_numeric", sa.Float(), nullable=False),
        sa.Column("brightness", sa.Float(), nullable=False),
        sa.Column("bright_t31", sa.Float(), nullable=True),
        sa.Column("frp", sa.Float(), nullable=False, server_default="0"),
        sa.Column("scan", sa.Float(), nullable=True),
        sa.Column("track", sa.Float(), nullable=True),
        sa.Column("daynight", sa.String(4), nullable=False, server_default="D"),
        sa.Column("observation_type", sa.String(64), nullable=False),
        sa.Column("is_confirmed_incident", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("thermal_filter_flag", sa.String(64), nullable=False),
        sa.Column("data_origin", sa.String(64), nullable=False),
        sa.Column("ingestion_run_id", sa.Integer(), sa.ForeignKey("ingestion_runs.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_fire_region_dt", "fire_observations", ["region_id", "acq_datetime"])
    op.create_index("ix_fire_origin_dt", "fire_observations", ["data_origin", "acq_datetime"])

    op.create_table(
        "weather_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("region_id", sa.Integer(), sa.ForeignKey("regions.id"), nullable=False),
        sa.Column("grid_lat", sa.Float(), nullable=False),
        sa.Column("grid_lon", sa.Float(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("temperature_c", sa.Float(), nullable=False),
        sa.Column("dewpoint_c", sa.Float(), nullable=True),
        sa.Column("relative_humidity_pct", sa.Float(), nullable=False),
        sa.Column("wind_speed_ms", sa.Float(), nullable=False),
        sa.Column("wind_direction_deg", sa.Float(), nullable=False),
        sa.Column("precipitation_mm", sa.Float(), nullable=False, server_default="0"),
        sa.Column("precip_7d_mm", sa.Float(), nullable=False, server_default="0"),
        sa.Column("precip_30d_mm", sa.Float(), nullable=False, server_default="0"),
        sa.Column("soil_moisture_m3m3", sa.Float(), nullable=False),
        sa.Column("ndvi", sa.Float(), nullable=False),
        sa.Column("vpd_kpa", sa.Float(), nullable=False),
        sa.Column("drought_index", sa.Float(), nullable=False),
        sa.Column("source_name", sa.String(64), nullable=False),
        sa.Column("data_origin", sa.String(64), nullable=False),
        sa.Column("ingestion_run_id", sa.Integer(), sa.ForeignKey("ingestion_runs.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_weather_region_obs", "weather_observations", ["region_id", "observed_at"])

    op.create_table(
        "ml_models",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("model_name", sa.String(128), nullable=False),
        sa.Column("algorithm", sa.String(64), nullable=False),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("horizon_hours", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("artifact_path", sa.String(512), nullable=False),
        sa.Column("training_samples", sa.Integer(), nullable=False),
        sa.Column("positive_samples", sa.Integer(), nullable=False),
        sa.Column("feature_names_json", sa.JSON(), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("shap_summary_json", sa.JSON(), nullable=False),
        sa.Column("dataset_provenance", sa.Text(), nullable=False),
        sa.Column("trained_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ml_models_horizon_active", "ml_models", ["horizon_hours", "is_active"])

    op.create_table(
        "risk_predictions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("region_id", sa.Integer(), sa.ForeignKey("regions.id"), nullable=False),
        sa.Column("model_id", sa.Integer(), sa.ForeignKey("ml_models.id"), nullable=False),
        sa.Column("grid_lat", sa.Float(), nullable=False),
        sa.Column("grid_lon", sa.Float(), nullable=False),
        sa.Column("horizon_hours", sa.Integer(), nullable=False),
        sa.Column("predicted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("target_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("probability", sa.Float(), nullable=False),
        sa.Column("risk_category", sa.String(32), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("uncertainty_margin", sa.Float(), nullable=False),
        sa.Column("data_freshness_hours", sa.Float(), nullable=False),
        sa.Column("data_origin", sa.String(64), nullable=False),
        sa.Column("features_snapshot_json", sa.JSON(), nullable=False),
        sa.Column("shap_contributions_json", sa.JSON(), nullable=False),
        sa.Column("limitations_note", sa.Text(), nullable=False),
    )
    op.create_index("ix_pred_region_horizon", "risk_predictions", ["region_id", "horizon_hours", "predicted_at"])

    op.create_table(
        "alert_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("region_id", sa.Integer(), sa.ForeignKey("regions.id"), nullable=True),
        sa.Column("horizon_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("probability_threshold", sa.Float(), nullable=False, server_default="0.6"),
        sa.Column("min_severity", sa.String(32), nullable=False, server_default="High"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("notify_in_app", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("rule_id", sa.Integer(), sa.ForeignKey("alert_rules.id"), nullable=True),
        sa.Column("region_id", sa.Integer(), sa.ForeignKey("regions.id"), nullable=False),
        sa.Column("prediction_id", sa.Integer(), sa.ForeignKey("risk_predictions.id"), nullable=True),
        sa.Column("severity", sa.String(32), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("probability", sa.Float(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("acknowledged_by", sa.String(255), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("acknowledgement_note", sa.Text(), nullable=True),
        sa.Column("data_origin", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_alerts_status_severity", "alerts", ["status", "severity"])

    op.create_table(
        "notification_preferences",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("in_app_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("min_severity", sa.String(32), nullable=False, server_default="High"),
        sa.Column("digest_frequency", sa.String(32), nullable=False, server_default="immediate"),
        sa.Column("email_channel_configured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("push_channel_configured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "generated_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("region_id", sa.Integer(), sa.ForeignKey("regions.id"), nullable=True),
        sa.Column("period_start", sa.String(32), nullable=False),
        sa.Column("period_end", sa.String(32), nullable=False),
        sa.Column("horizon_hours", sa.Integer(), nullable=False, server_default="24"),
        sa.Column("format", sa.String(16), nullable=False),
        sa.Column("file_path", sa.String(512), nullable=False),
        sa.Column("created_by", sa.String(255), nullable=True),
        sa.Column("data_origin", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    if is_postgres:
        op.execute("ALTER TABLE regions ADD COLUMN geom geometry(Geometry, 4326)")
        op.execute("CREATE INDEX idx_regions_geom ON regions USING GIST (geom)")
        op.execute("ALTER TABLE fire_observations ADD COLUMN geom geometry(Point, 4326)")
        op.execute("CREATE INDEX idx_fire_observations_geom ON fire_observations USING GIST (geom)")


def downgrade() -> None:
    for tbl in [
        "generated_reports",
        "notification_preferences",
        "alerts",
        "alert_rules",
        "risk_predictions",
        "ml_models",
        "weather_observations",
        "fire_observations",
        "ingestion_runs",
        "data_sources",
        "regions",
        "audit_logs",
        "users",
    ]:
        op.drop_table(tbl)
