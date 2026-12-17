import React, { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CloudSun,
  Cpu,
  Database,
  Droplets,
  Flame,
  RefreshCw,
  ShieldAlert,
  Thermometer,
  Wind,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { pyrionApi } from "../api/client";
import { DataOriginBadge, MetricTooltip, RiskBadge } from "../components/Badges";
import type { DashboardOverview, ModuleId } from "../types/pyrion";

interface Props {
  selectedRegionId?: number;
  horizonHours: 24 | 48 | 72;
  onNavigate: (mod: ModuleId, regionId?: number) => void;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const CommandCenter: React.FC<Props> = ({
  selectedRegionId,
  horizonHours,
  onNavigate,
  onNotify,
}) => {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await pyrionApi.getDashboardOverview(horizonHours, selectedRegionId);
      setData(res);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to load command center overview";
      setError(msg);
      onNotify("error", "Command Center Load Failed", msg);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [horizonHours, selectedRegionId]);

  if (loading && !data) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 animate-pulse">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="h-28 rounded-2xl bg-[#20212D] border border-[#2E3042]" />
        ))}
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="rounded-2xl bg-[#20212D] border border-[#D97985]/45 p-7 text-center">
        <AlertTriangle className="w-8 h-8 text-[#D97985] mx-auto mb-2" />
        <p className="text-sm font-semibold text-[#F5EBDD]">Unable to reach PYRION Intelligence Backend</p>
        <p className="text-xs text-[#AFA9C4] mt-1">{error}</p>
        <button
          onClick={load}
          className="mt-4 px-4 py-2 rounded-lg text-xs font-semibold bg-[#C9B8E8] text-[#151622]"
        >
          Retry Connection
        </button>
      </div>
    );
  }

  if (!data) return null;

  const env = data.environmental_conditions;

  return (
    <div className="space-y-5">
      {/* Operational Theater & Provenance Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-[#20212D] border border-[#2E3042] px-5 py-3.5">
        <div className="flex items-start sm:items-center gap-3.5">
          <div className="w-2.5 h-2.5 rounded-full bg-[#C9B8E8] mt-1 sm:mt-0 shrink-0" />
          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs font-semibold text-[#F5EBDD] tracking-wider uppercase">
                Tunisia Operational Theater · {horizonHours}h Horizon
              </span>
              <DataOriginBadge origin={data.data_mode} />
              {data.forecast_available ? (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[10px] font-mono uppercase tracking-wider bg-[#C9B8E8]/15 text-[#C9B8E8] border border-[#C9B8E8]/40">
                  <CloudSun className="w-3 h-3" /> Open-Meteo NWP Live
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[10px] font-mono uppercase tracking-wider bg-[#D97985]/15 text-[#D97985] border border-[#D97985]/40">
                  Forecast Disabled / Offline
                </span>
              )}
            </div>
            <p className="text-[11px] text-[#AFA9C4] mt-1">
              Future risk estimates use live Open-Meteo NWP forecasts strictly separated from historical ERA5 reanalysis &amp; unconfirmed FIRMS thermal anomalies.
            </p>
          </div>
        </div>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-[#151622] hover:bg-[#272836] text-[#F5EBDD] border border-[#2E3042] transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 text-[#C9B8E8] ${loading ? "animate-spin" : ""}`} />
          Refresh Telemetry
        </button>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase tracking-wider text-[#AFA9C4]">
              Thermal Anomalies (14d)
              <MetricTooltip text="Satellite radiant heat detections (VIIRS/MODIS) after excluding known industrial flare sites. Not automatically confirmed wildfires." />
            </span>
            <Flame className="w-4 h-4 text-[#D9A45B]" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold font-mono tabular-nums text-[#F5EBDD]">
              {data.kpis.active_thermal_anomalies_14d}
            </span>
            <span className="text-[11px] text-[#AFA9C4]">
              {data.kpis.confirmed_wildfire_incidents} confirmed
            </span>
          </div>
          <p className="text-[11px] text-[#AFA9C4]/80 mt-1.5">
            {data.kpis.filtered_non_wildfire_anomalies} non-wildfire anomalies filtered
          </p>
        </div>

        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase tracking-wider text-[#AFA9C4]">
              High / Extreme Risk Zones
              <MetricTooltip text="Governorates whose calibrated NWP-driven occurrence probability exceeds High (60%) or Extreme (80%) thresholds." />
            </span>
            <ShieldAlert className="w-4 h-4 text-[#D97985]" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold font-mono tabular-nums text-[#F5EBDD]">
              {data.kpis.high_risk_regions_count}
            </span>
            <span className="text-[11px] text-[#AFA9C4]">
              of {data.kpis.monitored_regions_count} governorates
            </span>
          </div>
          <p className="text-[11px] text-[#AFA9C4]/80 mt-1.5">
            Thresholds: High ≥ {Math.round(data.thresholds.high * 100)}% · Extreme ≥ {Math.round(data.thresholds.extreme * 100)}%
          </p>
        </div>

        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase tracking-wider text-[#AFA9C4]">
              Active Risk Alerts
            </span>
            <AlertTriangle className="w-4 h-4 text-[#D97985]" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold font-mono tabular-nums text-[#F5EBDD]">
              {data.kpis.active_alerts_count}
            </span>
            <button
              onClick={() => onNavigate("alerts")}
              className="text-[11px] text-[#C9B8E8] hover:text-[#F2C6D2] transition-colors"
            >
              Manage Alerts →
            </button>
          </div>
          <p className="text-[11px] text-[#AFA9C4]/80 mt-1.5">
            Persistent in-app triage active
          </p>
        </div>

        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <div className="flex items-center justify-between">
            <span className="text-[11px] uppercase tracking-wider text-[#AFA9C4]">
              Archive Observations
            </span>
            <Database className="w-4 h-4 text-[#C9B8E8]" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold font-mono tabular-nums text-[#F5EBDD]">
              {data.kpis.total_historical_observations}
            </span>
            <button
              onClick={() => onNavigate("data-management")}
              className="text-[11px] text-[#F2C6D2] hover:underline"
            >
              Data Sources →
            </button>
          </div>
          <p className="text-[11px] text-[#AFA9C4]/80 mt-1.5">
            Last sync: {data.last_ingestion?.completed_at ? new Date(data.last_ingestion.completed_at).toLocaleDateString() : "Baseline"}
          </p>
        </div>
      </div>

      {/* Middle Row: Regional Watchlist + Observation Cadence & Environmental Strip */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 flex flex-col">
          <div className="flex items-center justify-between mb-3.5">
            <div>
              <h3 className="text-sm font-semibold text-[#F5EBDD]">
                Top Vulnerability Governorates ({horizonHours}h)
              </h3>
              <p className="text-[11px] text-[#AFA9C4] mt-0.5">
                Platt-calibrated NWP occurrence probability
              </p>
            </div>
            <button
              onClick={() => onNavigate("geospatial-map")}
              className="text-xs text-[#C9B8E8] hover:text-[#F2C6D2] transition-colors"
            >
              Open Map →
            </button>
          </div>
          {data.all_region_risks.length === 0 ? (
            <div className="flex-1 flex flex-col items-center justify-center py-10 text-center text-xs text-[#AFA9C4]">
              <p className="font-medium text-[#F5EBDD]">Live Forecast Feed Unavailable</p>
              <p className="mt-1 max-w-xs">
                Historical ERA5 reanalysis is not substituted as a forecast. Open Predictive Risk to run an explicit Scenario Replay.
              </p>
            </div>
          ) : (
            <div className="space-y-2 flex-1 overflow-y-auto max-h-72 pr-1">
              {data.all_region_risks.slice(0, 8).map((r) => (
                <div
                  key={r.region_id}
                  onClick={() => onNavigate("predictive-risk", r.region_id)}
                  className="flex items-center justify-between p-3 rounded-xl bg-[#151622] border border-[#2E3042] hover:border-[#C9B8E8]/50 cursor-pointer transition-colors"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-[#F5EBDD]">{r.name}</span>
                      <span className="text-[10px] font-mono text-[#AFA9C4]">{r.code}</span>
                    </div>
                    <p className="text-[10px] text-[#AFA9C4]/80 mt-0.5">
                      Freshness: {r.data_freshness_hours}h · Inspect SHAP →
                    </p>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <span className="text-xs font-mono font-semibold text-[#F5EBDD] tabular-nums">
                      {(r.probability * 100).toFixed(1)}%
                    </span>
                    <RiskBadge category={r.risk_category} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-7 space-y-4">
          <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
            <div className="flex items-center justify-between mb-3">
              <div>
                <h3 className="text-sm font-semibold text-[#F5EBDD]">
                  Recent Observation Cadence
                </h3>
                <p className="text-[11px] text-[#AFA9C4]">
                  Monthly satellite thermal anomaly candidates (industrial flares excluded)
                </p>
              </div>
              <Activity className="w-4 h-4 text-[#C9B8E8]" />
            </div>
            <div className="h-44">
              {data.monthly_activity.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.monthly_activity}>
                    <defs>
                      <linearGradient id="cmdObsFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#C9B8E8" stopOpacity={0.35} />
                        <stop offset="95%" stopColor="#F2C6D2" stopOpacity={0.03} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" />
                    <XAxis dataKey="month" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <YAxis stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#151622",
                        borderColor: "#2E3042",
                        color: "#F5EBDD",
                        fontSize: "11px",
                        borderRadius: "10px",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="observations"
                      stroke="#C9B8E8"
                      strokeWidth={2}
                      fill="url(#cmdObsFill)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-full flex items-center justify-center text-xs text-[#AFA9C4]">
                  No thermal anomaly observations in active window.
                </div>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-3.5">
              <div className="flex items-center gap-1.5 text-[11px] text-[#AFA9C4]">
                <Thermometer className="w-3.5 h-3.5 text-[#D9A45B]" />
                Mean Temp
              </div>
              <p className="text-lg font-bold font-mono text-[#F5EBDD] mt-1 tabular-nums">
                {env.mean_temperature_c !== null ? `${env.mean_temperature_c}°C` : "N/A"}
              </p>
            </div>
            <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-3.5">
              <div className="flex items-center gap-1.5 text-[11px] text-[#AFA9C4]">
                <Droplets className="w-3.5 h-3.5 text-[#C9B8E8]" />
                Rel. Humidity
              </div>
              <p className="text-lg font-bold font-mono text-[#F5EBDD] mt-1 tabular-nums">
                {env.mean_relative_humidity_pct !== null ? `${env.mean_relative_humidity_pct}%` : "N/A"}
              </p>
            </div>
            <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-3.5">
              <div className="flex items-center gap-1.5 text-[11px] text-[#AFA9C4]">
                <Wind className="w-3.5 h-3.5 text-[#F2C6D2]" />
                10m Wind
              </div>
              <p className="text-lg font-bold font-mono text-[#F5EBDD] mt-1 tabular-nums">
                {env.mean_wind_speed_ms !== null ? `${env.mean_wind_speed_ms} m/s` : "N/A"}
              </p>
            </div>
            <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-3.5">
              <div className="flex items-center gap-1.5 text-[11px] text-[#AFA9C4]">
                <Activity className="w-3.5 h-3.5 text-[#C9B8E8]" />
                Mean NDVI
              </div>
              <p className="text-lg font-bold font-mono text-[#F5EBDD] mt-1 tabular-nums">
                {env.mean_ndvi !== null ? `${env.mean_ndvi}` : "N/A"}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Row: Active Models & Data Sources */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#C9B8E8]" />
              <h3 className="text-sm font-semibold text-[#F5EBDD]">Active ML Models by Horizon</h3>
            </div>
            <button onClick={() => onNavigate("model-intel")} className="text-xs text-[#C9B8E8] hover:text-[#F2C6D2]">
              Inspect Metrics →
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[10px] uppercase text-[#AFA9C4] border-b border-[#2E3042]">
                <tr>
                  <th className="py-2">Horizon</th>
                  <th className="py-2">Model</th>
                  <th className="py-2">Version</th>
                  <th className="py-2 text-right">ROC-AUC</th>
                  <th className="py-2 text-right">PR-AUC</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#2E3042]/70">
                {data.models_status.map((m) => (
                  <tr key={m.id} className="hover:bg-[#151622]/60">
                    <td className="py-2.5 font-mono text-[#F2C6D2]">{m.horizon_hours}h</td>
                    <td className="py-2.5 text-[#F5EBDD]">{m.model_name}</td>
                    <td className="py-2.5 font-mono text-[#AFA9C4]">{m.version}</td>
                    <td className="py-2.5 text-right font-mono tabular-nums text-[#C9B8E8]">
                      {m.roc_auc?.toFixed(3)}
                    </td>
                    <td className="py-2.5 text-right font-mono tabular-nums text-[#F5EBDD]">
                      {m.pr_auc?.toFixed(3)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <Database className="w-4 h-4 text-[#F2C6D2]" />
              <h3 className="text-sm font-semibold text-[#F5EBDD]">Data Ingestion Connectivity</h3>
            </div>
            <button onClick={() => onNavigate("data-management")} className="text-xs text-[#F2C6D2] hover:underline">
              Configure / Upload →
            </button>
          </div>
          <div className="space-y-2">
            {data.data_sources_summary.map((s) => (
              <div
                key={s.name}
                className="flex items-center justify-between p-3 rounded-xl bg-[#151622] border border-[#2E3042]"
              >
                <div>
                  <p className="text-xs font-medium text-[#F5EBDD]">{s.display_name}</p>
                  <p className="text-[10px] text-[#AFA9C4] mt-0.5">
                    {s.last_sync_at ? `Synced ${new Date(s.last_sync_at).toLocaleString()}` : "Awaiting API key or manual upload"}
                  </p>
                </div>
                <span
                  className={`text-[10px] font-mono uppercase px-2.5 py-0.5 rounded-md border ${
                    s.status === "configured"
                      ? "bg-[#C9B8E8]/15 text-[#C9B8E8] border-[#C9B8E8]/40"
                      : "bg-[#D9A45B]/12 text-[#D9A45B] border-[#D9A45B]/35"
                  }`}
                >
                  {s.status.replace("_", " ")}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
