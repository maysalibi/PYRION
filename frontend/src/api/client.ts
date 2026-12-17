import type {
  AlertItem,
  AlertRuleItem,
  AnalyticsResponse,
  AuditLogItem,
  DashboardOverview,
  DatasetOverviewResponse,
  FireObservation,
  ForecastProviderStatus,
  GeneratedReportItem,
  MLModelItem,
  NotificationPreferencesItem,
  RegionItem,
  RiskPredictionItem,
  UserProfile,
  WeatherTrendPoint,
} from "../types/pyrion";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function getStoredToken(): string | null {
  try {
    return sessionStorage.getItem("pyrion_token");
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      sessionStorage.setItem("pyrion_token", token);
    } else {
      sessionStorage.removeItem("pyrion_token");
    }
  } catch {
    // ignore storage restriction
  }
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || JSON.stringify(errBody);
    } catch {
      detail = await res.text();
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export const pyrionApi = {
  getHealth: () =>
    requestJson<{
      status: string;
      database_connected: boolean;
      database_backend: string;
      firms_api_configured: boolean;
      cds_api_configured: boolean;
    }>("/health"),

  login: async (email: string, password: string) => {
    const res = await requestJson<{ access_token: string; user: UserProfile }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(res.access_token);
    return res.user;
  },

  getMe: () => requestJson<UserProfile>("/auth/me"),

  getDashboardOverview: (horizonHours = 24, regionId?: number) => {
    const params = new URLSearchParams({ horizon_hours: String(horizonHours) });
    if (regionId) params.set("region_id", String(regionId));
    return requestJson<DashboardOverview>(`/dashboard/overview?${params.toString()}`);
  },

  getAuditLogs: (limit = 50) => requestJson<AuditLogItem[]>(`/audit-logs?limit=${limit}`),

  getRegions: () => requestJson<RegionItem[]>("/regions"),
  getRegionsGeoJson: () => requestJson<GeoJSON.FeatureCollection>("/regions/geojson"),
  importGeoJson: (geojson: unknown, countryCode = "TUN", bioclimaticZone = "Custom Imported Zone") =>
    requestJson<{ status: string; created: number; updated: number; message: string }>(
      "/regions/import-geojson",
      {
        method: "POST",
        body: JSON.stringify({ geojson, country_code: countryCode, bioclimatic_zone: bioclimaticZone }),
      }
    ),

  getActiveFires: (opts: { days?: number; regionId?: number; minConfidence?: number; includeFiltered?: boolean }) => {
    const p = new URLSearchParams({
      days: String(opts.days ?? 30),
      min_confidence: String(opts.minConfidence ?? 0),
      include_filtered: String(Boolean(opts.includeFiltered)),
      limit: "400",
    });
    if (opts.regionId) p.set("region_id", String(opts.regionId));
    return requestJson<{ total: number; items: FireObservation[] }>(`/fires?${p.toString()}`);
  },

  getFireClusters: (days = 180) =>
    requestJson<
      Array<{
        cluster_lat: number;
        cluster_lon: number;
        region_name: string;
        count: number;
        max_frp: number;
        avg_confidence: number;
        latest_acq: string;
        data_origin: string;
      }>
    >(`/fires/clusters?days=${days}`),

  confirmFireObservation: (fireId: number, confirmed: boolean) =>
    requestJson<{ id: number; is_confirmed_incident: boolean }>(
      `/fires/${fireId}/confirm?confirmed=${confirmed}`,
      { method: "POST" }
    ),

  getWeatherTrends: (regionId?: number, days = 90) => {
    const p = new URLSearchParams({ days: String(days) });
    if (regionId) p.set("region_id", String(regionId));
    return requestJson<{ region_id: number | null; days: number; series: WeatherTrendPoint[] }>(
      `/weather/trends?${p.toString()}`
    );
  },

  getForecastStatus: () => requestJson<ForecastProviderStatus>("/predictions/forecast-status"),

  getPredictions: (horizonHours: 24 | 48 | 72 = 24, refresh = false) =>
    requestJson<RiskPredictionItem[]>(`/predictions?horizon_hours=${horizonHours}&refresh=${refresh}`),

  getRiskMapGeoJson: (horizonHours: 24 | 48 | 72 = 24) =>
    requestJson<
      GeoJSON.FeatureCollection & { forecast_available?: boolean; forecast_error?: string | null }
    >(`/predictions/grid?horizon_hours=${horizonHours}`),

  runPrediction: (payload: {
    region_id: number;
    horizon_hours: 24 | 48 | 72;
    mode?: "live_forecast" | "scenario_replay";
    temperature_override_c?: number;
    humidity_override_pct?: number;
    wind_speed_override_ms?: number;
  }) =>
    requestJson<RiskPredictionItem>("/predictions/run", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getPredictionHistory: (regionId?: number, horizonHours?: number) => {
    const p = new URLSearchParams({ limit: "60" });
    if (regionId) p.set("region_id", String(regionId));
    if (horizonHours) p.set("horizon_hours", String(horizonHours));
    return requestJson<RiskPredictionItem[]>(`/predictions/history?${p.toString()}`);
  },

  getAnalytics: (regionId?: number, year?: number) => {
    const p = new URLSearchParams();
    if (regionId) p.set("region_id", String(regionId));
    if (year) p.set("year", String(year));
    const qs = p.toString();
    return requestJson<AnalyticsResponse>(`/analytics${qs ? `?${qs}` : ""}`);
  },

  getAlerts: (status?: string, severity?: string) => {
    const p = new URLSearchParams();
    if (status) p.set("status", status);
    if (severity) p.set("severity", severity);
    const qs = p.toString();
    return requestJson<AlertItem[]>(`/alerts${qs ? `?${qs}` : ""}`);
  },

  acknowledgeAlert: (alertId: number, status: "acknowledged" | "resolved", note?: string) =>
    requestJson<{ id: number; status: string }>(`/alerts/${alertId}/acknowledge`, {
      method: "POST",
      body: JSON.stringify({ status, note }),
    }),

  getAlertRules: () => requestJson<AlertRuleItem[]>("/alerts/rules"),

  updateAlertRule: (
    ruleId: number,
    patch: Partial<{ probability_threshold: number; min_severity: string; is_enabled: boolean }>
  ) =>
    requestJson<AlertRuleItem>(`/alerts/rules/${ruleId}`, {
      method: "PATCH",
      body: JSON.stringify(patch),
    }),

  getNotificationPreferences: () =>
    requestJson<NotificationPreferencesItem>("/alerts/preferences"),

  updateNotificationPreferences: (payload: {
    in_app_enabled: boolean;
    min_severity: string;
    digest_frequency: string;
  }) =>
    requestJson<NotificationPreferencesItem>("/alerts/preferences", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  getModels: (horizonHours?: number) =>
    requestJson<MLModelItem[]>(`/models${horizonHours ? `?horizon_hours=${horizonHours}` : ""}`),

  trainModels: (horizons: Array<24 | 48 | 72> = [24, 48, 72]) =>
    requestJson<{ status: string; trained_models: MLModelItem[] }>("/models/train", {
      method: "POST",
      body: JSON.stringify({ horizons }),
    }),

  activateModel: (modelId: number) =>
    requestJson<MLModelItem>(`/models/${modelId}/activate`, { method: "POST" }),

  getDatasetsOverview: () => requestJson<DatasetOverviewResponse>("/datasets"),

  getQualityReport: (horizonHours = 24) =>
    requestJson<Record<string, unknown>>(`/datasets/quality-report?horizon_hours=${horizonHours}`),

  syncFirms: (dayRange = 5, source = "VIIRS_SNPP_NRT") =>
    requestJson<{ status: string; inserted: number; skipped: number }>("/datasets/sync/firms", {
      method: "POST",
      body: JSON.stringify({ day_range: dayRange, source }),
    }),

  uploadFirmsCsv: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestJson<{ status: string; inserted: number; skipped: number; errors: string[] }>(
      "/datasets/upload/firms-csv",
      { method: "POST", body: fd }
    );
  },

  uploadEra5Netcdf: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return requestJson<{ status: string; inserted: number; errors: string[] }>(
      "/datasets/upload/era5-netcdf",
      { method: "POST", body: fd }
    );
  },

  getReports: () => requestJson<GeneratedReportItem[]>("/reports"),

  generateReport: (payload: {
    title?: string;
    region_id?: number;
    period_start: string;
    period_end: string;
    horizon_hours: 24 | 48 | 72;
    format: "pdf" | "csv";
  }) =>
    requestJson<GeneratedReportItem>("/reports/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
