import React, { useEffect, useState } from "react";
import { CheckCircle2, CloudDownload, CloudSun, Database, FileCheck, Shield, UploadCloud, XCircle } from "lucide-react";
import { pyrionApi } from "../api/client";
import { DataOriginBadge } from "../components/Badges";
import type { AuditLogItem, DatasetOverviewResponse, UserProfile } from "../types/pyrion";

interface Props {
  user: UserProfile | null;
  onRequireAuth: () => void;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const DataManagement: React.FC<Props> = ({ user, onRequireAuth, onNotify }) => {
  const [data, setData] = useState<DatasetOverviewResponse | null>(null);
  const [qualityReport, setQualityReport] = useState<Record<string, unknown> | null>(null);
  const [auditLogs, setAuditLogs] = useState<AuditLogItem[]>([]);
  const [syncing, setSyncing] = useState(false);

  const load = async () => {
    try {
      const [ov, qr] = await Promise.all([
        pyrionApi.getDatasetsOverview(),
        pyrionApi.getQualityReport(24),
      ]);
      setData(ov);
      setQualityReport(qr);
      if (user?.role === "admin") {
        try {
          setAuditLogs(await pyrionApi.getAuditLogs(25));
        } catch {
          setAuditLogs([]);
        }
      }
    } catch (err) {
      onNotify("error", "Data Overview Failed", err instanceof Error ? err.message : undefined);
    }
  };

  useEffect(() => {
    load();
  }, [user?.role]);

  const handleFirmsSync = async () => {
    if (!user || user.role === "viewer") {
      onRequireAuth();
      return;
    }
    setSyncing(true);
    try {
      const res = await pyrionApi.syncFirms(5);
      onNotify("success", "NASA FIRMS Sync Complete", `Inserted ${res.inserted} observations.`);
      load();
    } catch (err) {
      onNotify("error", "NASA FIRMS Sync Unavailable", err instanceof Error ? err.message : undefined);
    } finally {
      setSyncing(false);
    }
  };

  const handleUploadFirms = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!user || user.role === "viewer") {
      onRequireAuth();
      e.target.value = "";
      return;
    }
    try {
      const res = await pyrionApi.uploadFirmsCsv(file);
      onNotify("success", "FIRMS CSV Ingested", `Inserted ${res.inserted} rows, skipped ${res.skipped}.`);
      load();
    } catch (err) {
      onNotify("error", "CSV Upload Failed", err instanceof Error ? err.message : undefined);
    } finally {
      e.target.value = "";
    }
  };

  const handleUploadEra5 = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!user || user.role === "viewer") {
      onRequireAuth();
      e.target.value = "";
      return;
    }
    try {
      const res = await pyrionApi.uploadEra5Netcdf(file);
      onNotify("success", "ERA5 NetCDF Ingested", `Aligned ${res.inserted} regional weather records.`);
      load();
    } catch (err) {
      onNotify("error", "NetCDF Upload Failed", err instanceof Error ? err.message : undefined);
    } finally {
      e.target.value = "";
    }
  };

  if (!data) {
    return <div className="h-64 rounded-2xl bg-[#20212D] border border-[#2E3042] animate-pulse" />;
  }

  return (
    <div className="space-y-4">
      {/* External API Connectivity Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 space-y-3">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-[#F5EBDD]">NASA FIRMS Area Feed</h3>
              <p className="text-[11px] text-[#AFA9C4]">VIIRS / MODIS Active Fire CSV</p>
            </div>
            {data.connectivity.nasa_firms.configured ? (
              <span className="inline-flex items-center gap-1 text-xs text-[#C9B8E8] whitespace-nowrap shrink-0">
                <CheckCircle2 className="w-4 h-4" /> Configured
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs text-[#D9A45B] whitespace-nowrap shrink-0">
                <XCircle className="w-4 h-4" /> Sample Mode
              </span>
            )}
          </div>
          <p className="text-[11px] text-[#AFA9C4]">
            Set <code className="text-[#C9B8E8] font-mono">{data.connectivity.nasa_firms.setup_env_var}</code> in <code className="font-mono">.env</code> or upload an exported FIRMS CSV.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={handleFirmsSync}
              disabled={syncing}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-[#C9B8E8] hover:bg-[#F2C6D2] text-[#151622] transition-colors disabled:opacity-50"
            >
              <CloudDownload className="w-3.5 h-3.5" />
              {syncing ? "Syncing..." : "Sync FIRMS (5d)"}
            </button>
            <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#151622] hover:bg-[#272836] text-[#F5EBDD] border border-[#2E3042] cursor-pointer">
              <UploadCloud className="w-3.5 h-3.5 text-[#F2C6D2]" />
              Upload CSV
              <input type="file" accept=".csv" onChange={handleUploadFirms} className="hidden" />
            </label>
          </div>
        </div>

        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 space-y-3">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-[#F5EBDD]">Copernicus ERA5 (Historical)</h3>
              <p className="text-[11px] text-[#AFA9C4]">Reanalysis NetCDF — NOT a forecast</p>
            </div>
            {data.connectivity.copernicus_cds.configured ? (
              <span className="inline-flex items-center gap-1 text-xs text-[#C9B8E8] whitespace-nowrap shrink-0">
                <CheckCircle2 className="w-4 h-4" /> Configured
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs text-[#D9A45B] whitespace-nowrap shrink-0">
                <XCircle className="w-4 h-4" /> Sample Mode
              </span>
            )}
          </div>
          <p className="text-[11px] text-[#AFA9C4]">
            Set <code className="text-[#C9B8E8] font-mono">{data.connectivity.copernicus_cds.setup_env_var}</code> in <code className="font-mono">.env</code> or upload an ERA5 NetCDF (<code className="font-mono">.nc</code>).
          </p>
          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#151622] hover:bg-[#272836] text-[#F5EBDD] border border-[#2E3042] cursor-pointer">
            <UploadCloud className="w-3.5 h-3.5 text-[#C9B8E8]" />
            Upload ERA5 NetCDF (.nc)
            <input type="file" accept=".nc" onChange={handleUploadEra5} className="hidden" />
          </label>
        </div>

        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-[#F5EBDD]">Open-Meteo NWP Forecast</h3>
              <p className="text-[11px] text-[#AFA9C4]">Live 24h / 48h / 72h Future Weather</p>
            </div>
            {data.connectivity.open_meteo_forecast?.enabled ? (
              <span className="inline-flex items-center gap-1 text-xs text-[#C9B8E8]">
                <CloudSun className="w-4 h-4" /> Active
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs text-[#D97985]">
                <XCircle className="w-4 h-4" /> Disabled
              </span>
            )}
          </div>
          <p className="text-[11px] text-[#AFA9C4]">
            Provides genuine hourly NWP predictions for Tunisia's 24 governorates. ERA5 is never substituted when offline.
          </p>
          <p className="text-[10px] font-mono text-[#F2C6D2]">
            {data.connectivity.open_meteo_forecast?.last_fetched_at
              ? `Last NWP Fetch: ${new Date(data.connectivity.open_meteo_forecast.last_fetched_at).toLocaleString()}`
              : "Fetches on demand per horizon"}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[#F5EBDD] flex items-center gap-2">
            <Database className="w-4 h-4 text-[#F2C6D2]" />
            Stored Records by Data Origin
          </h3>
          <div className="space-y-2 text-xs">
            {(["real_observation", "user_upload", "simulated_demonstration"] as const).map((origin) => (
              <div key={origin} className="p-3 rounded-xl bg-[#151622] border border-[#2E3042] flex flex-wrap items-center justify-between gap-2">
                <DataOriginBadge origin={origin} />
                <div className="font-mono text-[11px] text-[#F5EBDD] whitespace-nowrap">
                  Fires: {data.record_counts_by_origin.fire_observations[origin] ?? 0} · Weather:{" "}
                  {data.record_counts_by_origin.weather_observations[origin] ?? 0}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-7 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <h3 className="text-sm font-semibold text-[#F5EBDD] mb-3 flex items-center gap-2">
            <FileCheck className="w-4 h-4 text-[#C9B8E8]" />
            10-Stage Pipeline Data Quality Audit (24h · Embargo={String(qualityReport?.embargo_days ?? 1)}d)
          </h3>
          {qualityReport && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
              {[
                ["Validated Weather", qualityReport.validated_weather_rows],
                ["Rejected Out-of-Bounds", qualityReport.rejected_weather_rows],
                ["Filtered Flares/Noise", qualityReport.filtered_non_wildfire_anomalies],
                ["Duplicates Removed", Number(qualityReport.duplicate_weather_removed || 0) + Number(qualityReport.duplicate_fires_removed || 0)],
                ["Aligned Samples", qualityReport.aligned_samples],
                ["Positive Labels", qualityReport.positive_labels],
                ["Train / Cal / Test", `${qualityReport.train_samples} / ${qualityReport.cal_samples ?? 0} / ${qualityReport.test_samples}`],
                ["Regions Covered", qualityReport.spatial_regions_covered],
              ].map(([k, v]) => (
                <div key={String(k)} className="p-3 rounded-xl bg-[#151622] border border-[#2E3042]">
                  <span className="block text-[10px] text-[#AFA9C4]">{String(k)}</span>
                  <span className="font-mono font-semibold text-[#F5EBDD]">{String(v)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
        <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2">Ingestion Run History</h3>
        <div className="overflow-x-auto max-h-56 overflow-y-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[10px] uppercase text-[#AFA9C4] border-b border-[#2E3042]">
              <tr>
                <th className="py-2">Started (UTC)</th>
                <th className="py-2">Source</th>
                <th className="py-2">Origin</th>
                <th className="py-2">Status</th>
                <th className="py-2 text-right">Inserted</th>
                <th className="py-2 text-right">Rejected</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#2E3042]/70">
              {data.ingestion_history.map((run) => (
                <tr key={run.id}>
                  <td className="py-2 font-mono text-[#AFA9C4]">{new Date(run.started_at).toLocaleString()}</td>
                  <td className="py-2 text-[#F5EBDD]">{run.source_name}</td>
                  <td className="py-2">
                    <DataOriginBadge origin={run.data_origin} />
                  </td>
                  <td className="py-2 font-mono text-[#C9B8E8]">{run.status}</td>
                  <td className="py-2 text-right font-mono text-[#F5EBDD]">{run.records_inserted}</td>
                  <td className="py-2 text-right font-mono text-[#AFA9C4]">{run.records_rejected}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {user?.role === "admin" && auditLogs.length > 0 && (
        <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2 flex items-center gap-2">
            <Shield className="w-4 h-4 text-[#F2C6D2]" />
            Administrative Audit Trail
          </h3>
          <div className="overflow-x-auto max-h-44 overflow-y-auto">
            <table className="w-full text-xs text-left">
              <thead className="text-[10px] uppercase text-[#AFA9C4] border-b border-[#2E3042]">
                <tr>
                  <th className="py-1.5">Timestamp</th>
                  <th className="py-1.5">Actor</th>
                  <th className="py-1.5">Action</th>
                  <th className="py-1.5">Resource</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#2E3042]/70">
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="py-1.5 font-mono text-[#AFA9C4]">{new Date(log.created_at).toLocaleString()}</td>
                    <td className="py-1.5 text-[#F5EBDD]">{log.actor_email}</td>
                    <td className="py-1.5 font-mono text-[#C9B8E8]">{log.action}</td>
                    <td className="py-1.5 text-[#AFA9C4]">{log.resource_type}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
