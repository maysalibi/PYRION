import React, { useEffect, useState } from "react";
import { BarChart3, Download } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { pyrionApi } from "../api/client";
import { DataOriginBadge } from "../components/Badges";
import { SelectField } from "../components/SelectField";
import type { AnalyticsResponse, RegionItem } from "../types/pyrion";

interface Props {
  regions: RegionItem[];
  selectedRegionId?: number;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const HistoricalAnalytics: React.FC<Props> = ({ regions, selectedRegionId, onNotify }) => {
  const [regionFilter, setRegionFilter] = useState<number | undefined>(selectedRegionId);
  const [yearFilter, setYearFilter] = useState<number | undefined>(undefined);
  const [data, setData] = useState<AnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setRegionFilter(selectedRegionId);
  }, [selectedRegionId]);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        setData(await pyrionApi.getAnalytics(regionFilter, yearFilter));
      } catch (err) {
        onNotify("error", "Analytics Load Failed", err instanceof Error ? err.message : undefined);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [regionFilter, yearFilter]);

  const handleExportCsv = () => {
    if (!data) return;
    const rows = [
      ["Governorate", "Code", "Zone", "ForestCoverPct", "Observations", "TotalFRP_MW"].join(","),
      ...data.regional_hotspots.map((h) =>
        [h.name, h.code, `"${h.bioclimatic_zone}"`, h.forest_cover_pct, h.observations, h.total_frp].join(",")
      ),
    ];
    const blob = new Blob([rows.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "pyrion_historical_hotspots.csv";
    a.click();
    URL.revokeObjectURL(url);
    onNotify("success", "Analytics Exported", "Saved pyrion_historical_hotspots.csv");
  };

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <SelectField
            value={regionFilter ?? ""}
            onChange={(e) => setRegionFilter(e.target.value ? Number(e.target.value) : undefined)}
          >
            <option value="">All Tunisia (24 Governorates)</option>
            {regions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} ({r.code})
              </option>
            ))}
          </SelectField>
          <SelectField
            value={yearFilter ?? ""}
            onChange={(e) => setYearFilter(e.target.value ? Number(e.target.value) : undefined)}
          >
            <option value="">All Years (2022–2026)</option>
            {[2026, 2025, 2024, 2023, 2022].map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </SelectField>
          {data?.data_origins?.map((o) => <DataOriginBadge key={o} origin={o} />)}
        </div>
        <button
          onClick={handleExportCsv}
          disabled={!data}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-medium bg-[#151622] hover:bg-[#272836] text-[#F2C6D2] border border-[#2E3042] transition-colors"
        >
          <Download className="w-3.5 h-3.5" />
          Export Hotspots CSV
        </button>
      </div>

      {loading && !data ? (
        <div className="h-64 rounded-2xl bg-[#20212D] border border-[#2E3042] animate-pulse" />
      ) : data ? (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-7 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
              <h3 className="text-sm font-semibold text-[#F5EBDD] mb-1 flex items-center gap-2">
                <BarChart3 className="w-4 h-4 text-[#C9B8E8]" />
                Seasonal Wildfire Anomaly Distribution ({data.total_observations} records)
              </h3>
              <p className="text-[11px] text-[#AFA9C4] mb-3">
                Mediterranean summer peak concentration (June–September)
              </p>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.seasonal_pattern}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" />
                    <XAxis dataKey="month" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <YAxis stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }}
                    />
                    <Bar dataKey="observations" fill="#C9B8E8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="lg:col-span-5 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
              <h3 className="text-sm font-semibold text-[#F5EBDD] mb-1">Year-over-Year Archive Comparison</h3>
              <p className="text-[11px] text-[#AFA9C4] mb-3">Annual thermal anomaly count by archive year</p>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.yearly_comparison}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" />
                    <XAxis dataKey="year" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <YAxis stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }}
                    />
                    <Bar dataKey="observations" fill="#F2C6D2" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <div className="lg:col-span-5 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
              <h3 className="text-sm font-semibold text-[#F5EBDD] mb-1">Meteorological Pearson Correlations (r)</h3>
              <p className="text-[11px] text-[#AFA9C4] mb-3">
                Empirical linear correlation with daily occurrence (correlation ≠ causation)
              </p>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.meteorological_correlations} layout="vertical" margin={{ left: 8 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" horizontal={false} />
                    <XAxis type="number" domain={[-0.6, 0.6]} stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <YAxis dataKey="label" type="category" width={155} stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#F5EBDD" }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }}
                    />
                    <Bar dataKey="pearson_r" radius={[0, 4, 4, 0]}>
                      {data.meteorological_correlations.map((c, idx) => (
                        <Cell key={idx} fill={c.pearson_r >= 0 ? "#D9A45B" : "#C9B8E8"} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="lg:col-span-7 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
              <h3 className="text-sm font-semibold text-[#F5EBDD] mb-3">Historical Hotspot Governorates</h3>
              <div className="overflow-x-auto max-h-60 overflow-y-auto">
                <table className="w-full text-xs text-left">
                  <thead className="sticky top-0 bg-[#20212D] text-[10px] uppercase text-[#AFA9C4] border-b border-[#2E3042]">
                    <tr>
                      <th className="py-2">Governorate</th>
                      <th className="py-2">Bioclimatic Zone</th>
                      <th className="py-2 text-right">Forest %</th>
                      <th className="py-2 text-right">Detections</th>
                      <th className="py-2 text-right">Total FRP (MW)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#2E3042]/70">
                    {data.regional_hotspots.map((h) => (
                      <tr key={h.code} className="hover:bg-[#151622]/70">
                        <td className="py-2 font-medium text-[#F5EBDD]">{h.name}</td>
                        <td className="py-2 text-[#AFA9C4]">{h.bioclimatic_zone}</td>
                        <td className="py-2 text-right font-mono text-[#F2C6D2]">{h.forest_cover_pct}%</td>
                        <td className="py-2 text-right font-mono font-semibold text-[#D9A45B]">{h.observations}</td>
                        <td className="py-2 text-right font-mono text-[#F5EBDD]">{h.total_frp}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
};
