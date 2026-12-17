export type RiskCategory = "Very Low" | "Low" | "Moderate" | "High" | "Extreme" | "Forecast Unavailable";

export type ModuleId =
  | "command-center"
  | "live-fires"
  | "predictive-risk"
  | "geospatial-map"
  | "historical-analytics"
  | "environmental-intel"
  | "alerts"
  | "model-intel"
  | "data-management"
  | "reports";

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  role: "viewer" | "analyst" | "admin";
  is_active: boolean;
}

export interface RegionItem {
  id: number;
  code: string;
  name: string;
  name_local?: string | null;
  country_code: string;
  region_type: string;
  bioclimatic_zone: string;
  centroid_lat: number;
  centroid_lon: number;
  area_km2: number;
  forest_cover_pct: number;
  mean_elevation_m: number;
  mean_slope_deg: number;
  dominant_land_cover: string;
}

export interface FireObservation {
  id: number;
  external_id: string;
  region_id: number | null;
  region_name: string | null;
  latitude: number;
  longitude: number;
  acq_date: string;
  acq_time: string;
  acq_datetime: string;
  satellite: string;
  instrument: string;
  confidence: string;
  confidence_numeric: number;
  brightness: number;
  bright_t31: number | null;
  frp: number;
  daynight: string;
  observation_type: string;
  is_confirmed_incident: boolean;
  thermal_filter_flag: string;
  data_origin: string;
  classification_note: string;
}

export interface ShapContribution {
  feature: string;
  label: string;
  value: number;
  shap_value: number;
  direction: "increases_risk" | "reduces_risk";
}

export interface RiskPredictionItem {
  id: number;
  region_id: number;
  region_code: string;
  region_name: string;
  bioclimatic_zone: string;
  model_id: number;
  model_version: string;
  model_algorithm: string;
  calibration_method?: string;
  weather_basis?: "live_nwp_forecast" | "scenario_replay_historical_baseline" | string;
  grid_lat: number;
  grid_lon: number;
  horizon_hours: 24 | 48 | 72;
  predicted_at: string;
  target_timestamp: string;
  probability: number;
  risk_category: RiskCategory;
  confidence_score: number;
  uncertainty_margin: number;
  data_freshness_hours: number;
  data_origin: string;
  features_snapshot: Record<string, number>;
  shap_contributions: ShapContribution[];
  limitations_note: string;
  triggered_alerts_count?: number;
}

export interface ForecastProviderStatus {
  provider: string;
  display_name: string;
  enabled: boolean;
  base_url: string;
  last_fetched_at: string | null;
  last_error: string | null;
  cached_horizons: number[];
}

export interface DashboardOverview {
  generated_at: string;
  data_mode: string;
  data_origins: string[];
  forecast_available?: boolean;
  forecast_status?: ForecastProviderStatus;
  kpis: {
    active_thermal_anomalies_14d: number;
    confirmed_wildfire_incidents: number;
    total_historical_observations: number;
    filtered_non_wildfire_anomalies: number;
    high_risk_regions_count: number;
    active_alerts_count: number;
    monitored_regions_count: number;
  };
  high_risk_zones: Array<{
    region_id: number;
    code: string;
    name: string;
    bioclimatic_zone: string;
    probability: number;
    risk_category: RiskCategory;
    predicted_at: string;
    data_origin: string;
  }>;
  all_region_risks: Array<{
    region_id: number;
    code: string;
    name: string;
    probability: number;
    risk_category: RiskCategory;
    predicted_at: string;
    data_freshness_hours: number;
    data_origin: string;
  }>;
  environmental_conditions: {
    mean_temperature_c: number | null;
    mean_relative_humidity_pct: number | null;
    mean_wind_speed_ms: number | null;
    mean_soil_moisture: number | null;
    mean_ndvi: number | null;
    latest_observed_at: string | null;
  };
  monthly_activity: Array<{ month: string; observations: number }>;
  models_status: Array<{
    id: number;
    model_name: string;
    algorithm: string;
    version: string;
    horizon_hours: number;
    roc_auc: number;
    pr_auc: number;
    trained_at: string;
  }>;
  data_sources_summary: Array<{
    name: string;
    display_name: string;
    status: string;
    last_sync_at: string | null;
    records_count: number;
  }>;
  last_ingestion: {
    source_name: string;
    status: string;
    data_origin: string;
    records_inserted: number;
    completed_at: string | null;
  } | null;
  thresholds: {
    low: number;
    moderate: number;
    high: number;
    extreme: number;
  };
}

export interface AlertItem {
  id: number;
  rule_id: number | null;
  region_id: number;
  region_code: string;
  region_name: string;
  prediction_id: number | null;
  severity: string;
  title: string;
  message: string;
  probability: number;
  status: "active" | "acknowledged" | "resolved";
  acknowledged_by: string | null;
  acknowledged_at: string | null;
  acknowledgement_note: string | null;
  data_origin: string;
  created_at: string;
}

export interface AlertRuleItem {
  id: number;
  name: string;
  region_id: number | null;
  horizon_hours: number;
  probability_threshold: number;
  min_severity: "Moderate" | "High" | "Extreme";
  is_enabled: boolean;
  notify_in_app: boolean;
  updated_at: string;
}

export interface NotificationPreferencesItem {
  in_app_enabled: boolean;
  min_severity: "Moderate" | "High" | "Extreme";
  digest_frequency: "immediate" | "daily" | "weekly";
  email_channel_configured: boolean;
  push_channel_configured: boolean;
  channel_notice?: string;
}

export interface MLModelItem {
  id: number;
  model_name: string;
  algorithm: string;
  version: string;
  horizon_hours: number;
  is_active: boolean;
  training_samples: number;
  positive_samples: number;
  feature_names: string[];
  metrics: {
    precision: number;
    recall: number;
    f1_score: number;
    roc_auc: number;
    pr_auc: number;
    brier_score: number;
    brier_skill_score?: number;
    ece?: number;
    calibration_method?: string;
    embargo_days?: number;
    confusion_matrix: number[][];
    calibration_bins: Array<{ mean_predicted: number; fraction_positive: number; ideal?: number }>;
    spatial_cv_roc_auc?: number | null;
    test_support?: number;
    test_positives?: number;
  };
  shap_summary: Record<string, number>;
  dataset_provenance: string;
  trained_at: string;
}

export interface AnalyticsResponse {
  total_observations: number;
  data_origins: string[];
  seasonal_pattern: Array<{ month: string; month_num: number; observations: number; avg_frp: number }>;
  yearly_comparison: Array<{ year: number; observations: number }>;
  regional_hotspots: Array<{
    region_id: number;
    code: string;
    name: string;
    bioclimatic_zone: string;
    forest_cover_pct: number;
    observations: number;
    total_frp: number;
  }>;
  meteorological_correlations: Array<{
    feature: string;
    label: string;
    pearson_r: number;
    sample_size: number;
  }>;
}

export interface WeatherTrendPoint {
  date: string;
  temperature_c: number;
  relative_humidity_pct: number;
  wind_speed_ms: number;
  precipitation_mm: number;
  soil_moisture_m3m3: number;
  ndvi: number;
  vpd_kpa: number;
  drought_index: number;
  data_origin: string;
}

export interface DatasetOverviewResponse {
  connectivity: {
    nasa_firms: {
      configured: boolean;
      default_source: string;
      setup_env_var: string;
      registration_url: string;
    };
    copernicus_cds: {
      configured: boolean;
      cds_url: string;
      setup_env_var: string;
      registration_url: string;
      role?: string;
    };
    open_meteo_forecast?: ForecastProviderStatus;
  };
  sources: Array<{
    id: number;
    name: string;
    display_name: string;
    provider: string;
    status: string;
    last_sync_at: string | null;
    records_count: number;
    spatial_resolution: string;
    temporal_coverage: string;
    license_info: string;
    provenance_notes: string;
  }>;
  record_counts_by_origin: {
    fire_observations: Record<string, number>;
    weather_observations: Record<string, number>;
  };
  ingestion_history: Array<{
    id: number;
    source_name: string;
    status: string;
    data_origin: string;
    started_at: string;
    completed_at: string | null;
    records_fetched: number;
    records_inserted: number;
    records_rejected: number;
    error_message: string | null;
  }>;
}

export interface AuditLogItem {
  id: number;
  actor_email: string;
  action: string;
  resource_type: string;
  resource_id: string | null;
  details: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}

export interface GeneratedReportItem {
  id: number;
  title: string;
  region_id: number | null;
  region_name: string;
  period_start: string;
  period_end: string;
  horizon_hours: number;
  format: "pdf" | "csv";
  created_by: string;
  data_origin: string;
  created_at: string;
  download_url: string;
}
