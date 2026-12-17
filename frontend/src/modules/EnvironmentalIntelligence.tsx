import React, { useEffect, useState } from "react";
import { Droplets, Leaf, Thermometer, Wind } from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { pyrionApi } from "../api/client";
import { DataOriginBadge } from "../components/Badges";
import { SelectField } from "../components/SelectField";
import type { RegionItem, WeatherTrendPoint } from "../types/pyrion";

interface Props {
  regions: RegionItem[];
  selectedRegionId?: number;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const EnvironmentalIntelligence: React.FC<Props> = ({ regions, selectedRegionId, onNotify }) => {
  const [regionFilter, setRegionFilter] = useState<number | undefined>(selectedRegionId);
  const [days, setDays] = useState(90);
  const [series, setSeries] = useState<WeatherTrendPoint[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setRegionFilter(selectedRegionId);
  }, [selectedRegionId]);

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const res = await pyrionApi.getWeatherTrends(regionFilter, days);
        setSeries(res.series);
      } catch (err) {
        onNotify("error", "Weather Trends Load Failed", err instanceof Error ? err.message : undefined);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [regionFilter, days]);

  const latest = series[series.length - 1];

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <SelectField
            value={regionFilter ?? ""}
            onChange={(e) => setRegionFilter(e.target.value ? Number(e.target.value) : undefined)}
          >
            <option value="">All Tunisia Mean</option>
            {regions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} ({r.code})
              </option>
            ))}
          </SelectField>
          <SelectField value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={30}>30-Day Window</option>
            <option value={90}>90-Day Window</option>
            <option value={180}>180-Day Window</option>
            <option value={365}>365-Day Annual Cycle</option>
          </SelectField>
          {latest && <DataOriginBadge origin={latest.data_origin} />}
        </div>

        {latest && (
          <div className="flex flex-wrap items-center gap-4 text-xs font-mono">
            <span className="text-[#D9A45B]">T: {latest.temperature_c}°C</span>
            <span className="text-[#C9B8E8]">RH: {latest.relative_humidity_pct}%</span>
            <span className="text-[#F2C6D2]">Wind: {latest.wind_speed_ms} m/s</span>
            <span className="text-[#D97985]">VPD: {latest.vpd_kpa} kPa</span>
            <span className="text-[#F5EBDD]">NDVI: {latest.ndvi}</span>
          </div>
        )}
      </div>

      {loading && series.length === 0 ? (
        <div className="h-64 rounded-2xl bg-[#20212D] border border-[#2E3042] animate-pulse" />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
            <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2 flex items-center gap-2">
              <Thermometer className="w-4 h-4 text-[#D9A45B]" />
              2m Temperature (°C) &amp; Vapor Pressure Deficit (kPa × 10)
            </h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={series.map((d) => ({ ...d, vpd10: Number((d.vpd_kpa * 10).toFixed(2)) }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" />
                  <XAxis dataKey="date" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} minTickGap={25} />
                  <YAxis stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                  <Tooltip contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }} />
                  <Line type="monotone" dataKey="temperature_c" name="Temp (°C)" stroke="#D9A45B" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="vpd10" name="VPD (×10 kPa)" stroke="#D97985" dot={false} strokeWidth={1.6} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
            <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2 flex items-center gap-2">
              <Droplets className="w-4 h-4 text-[#C9B8E8]" />
              Relative Humidity (%) &amp; Composite Dryness Index
            </h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" />
                  <XAxis dataKey="date" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} minTickGap={25} />
                  <YAxis stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                  <Tooltip contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }} />
                  <Line type="monotone" dataKey="relative_humidity_pct" name="RH (%)" stroke="#C9B8E8" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="drought_index" name="Dryness Index" stroke="#D97985" dot={false} strokeWidth={1.8} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
            <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2 flex items-center gap-2">
              <Wind className="w-4 h-4 text-[#F2C6D2]" />
              Surface Wind Speed (m/s) &amp; Daily Rainfall (mm)
            </h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" />
                  <XAxis dataKey="date" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} minTickGap={25} />
                  <YAxis stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                  <Tooltip contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }} />
                  <Area type="monotone" dataKey="precipitation_mm" name="Precip (mm)" stroke="#C9B8E8" fill="#C9B8E8" fillOpacity={0.22} />
                  <Area type="monotone" dataKey="wind_speed_ms" name="Wind (m/s)" stroke="#F2C6D2" fill="#F2C6D2" fillOpacity={0.14} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
            <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2 flex items-center gap-2">
              <Leaf className="w-4 h-4 text-[#C9B8E8]" />
              Topsoil Moisture (m³/m³) &amp; Vegetation NDVI
            </h3>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={series}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" />
                  <XAxis dataKey="date" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} minTickGap={25} />
                  <YAxis domain={[0, 0.85]} stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                  <Tooltip contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }} />
                  <Line type="monotone" dataKey="ndvi" name="NDVI" stroke="#F2C6D2" dot={false} strokeWidth={2} />
                  <Line type="monotone" dataKey="soil_moisture_m3m3" name="Soil Moisture" stroke="#C9B8E8" dot={false} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
