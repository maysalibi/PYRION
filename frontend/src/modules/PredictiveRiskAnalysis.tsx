import React, { useEffect, useState } from "react";
import { BrainCircuit, CloudSun, Play, Sliders, Sparkles } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { pyrionApi } from "../api/client";
import { DataOriginBadge, MetricTooltip, RiskBadge } from "../components/Badges";
import { SelectField } from "../components/SelectField";
import type { RegionItem, RiskPredictionItem } from "../types/pyrion";

interface Props {
  regions: RegionItem[];
  selectedRegionId?: number;
  horizonHours: 24 | 48 | 72;
  onHorizonChange: (h: 24 | 48 | 72) => void;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const PredictiveRiskAnalysis: React.FC<Props> = ({
  regions,
  selectedRegionId,
  horizonHours,
  onHorizonChange,
  onNotify,
}) => {
  const [regionId, setRegionId] = useState<number>(selectedRegionId || 9);
  const [mode, setMode] = useState<"live_forecast" | "scenario_replay">("live_forecast");
  const [tempOverride, setTempOverride] = useState(36);
  const [rhOverride, setRhOverride] = useState(24);
  const [windOverride, setWindOverride] = useState(8.5);
  const [prediction, setPrediction] = useState<RiskPredictionItem | null>(null);
  const [forecastError, setForecastError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    if (selectedRegionId) {
      setRegionId(selectedRegionId);
    } else if (regions.length > 0 && !regions.some((r) => r.id === regionId)) {
      const jendouba = regions.find((r) => r.code === "TN-32") || regions[0];
      setRegionId(jendouba.id);
    }
  }, [selectedRegionId, regions]);

  const loadLatestForRegion = async () => {
    setForecastError(null);
    try {
      const list = await pyrionApi.getPredictions(horizonHours);
      const match = list.find((p) => p.region_id === regionId) || list[0];
      if (match) setPrediction(match);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Live forecast unavailable";
      setForecastError(msg);
    }
  };

  useEffect(() => {
    if (regions.length > 0) {
      loadLatestForRegion();
    }
  }, [regionId, horizonHours, regions.length]);

  const handleRunInference = async () => {
    setRunning(true);
    setForecastError(null);
    try {
      const res = await pyrionApi.runPrediction({
        region_id: regionId,
        horizon_hours: horizonHours,
        mode,
        ...(mode === "scenario_replay"
          ? {
              temperature_override_c: tempOverride,
              humidity_override_pct: rhOverride,
              wind_speed_override_ms: windOverride,
            }
          : {}),
      });
      setPrediction(res);
      onNotify(
        "success",
        `${mode === "live_forecast" ? "Live NWP Forecast" : "Scenario Replay"} Complete`,
        `${res.region_name} (${horizonHours}h): ${(res.probability * 100).toFixed(1)}% (${res.risk_category})`
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Inference failed";
      setForecastError(msg);
      onNotify("error", "Risk Inference Blocked", msg);
    } finally {
      setRunning(false);
    }
  };

  const shapChartData =
    prediction?.shap_contributions.slice(0, 8).map((c) => ({
      name: c.label,
      shap: c.shap_value,
      val: c.value,
    })) || [];

  return (
    <div className="space-y-4">
      {/* Control Deck */}
      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div className="flex flex-wrap items-end gap-4">
            <div>
              <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">
                Target Governorate
              </label>
              <SelectField
                value={regionId}
                onChange={(e) => setRegionId(Number(e.target.value))}
                className="min-w-[240px]"
              >
                {regions.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name} ({r.code}) — {r.bioclimatic_zone}
                  </option>
                ))}
              </SelectField>
            </div>

            <div>
              <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">
                Validated Horizon
              </label>
              <div className="inline-flex rounded-lg bg-[#151622] border border-[#2E3042] p-0.5">
                {([24, 48, 72] as const).map((h) => (
                  <button
                    key={h}
                    onClick={() => onHorizonChange(h)}
                    className={`px-3 py-1.5 rounded-md text-xs font-mono transition-colors ${
                      horizonHours === h
                        ? "bg-[#C9B8E8] text-[#151622] font-semibold"
                        : "text-[#AFA9C4] hover:text-[#F5EBDD]"
                    }`}
                  >
                    {h}h
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">
                Meteorological Input Mode
              </label>
              <div className="inline-flex rounded-lg bg-[#151622] border border-[#2E3042] p-0.5">
                <button
                  onClick={() => setMode("live_forecast")}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs transition-colors ${
                    mode === "live_forecast"
                      ? "bg-[#C9B8E8] text-[#151622] font-semibold"
                      : "text-[#AFA9C4] hover:text-[#F5EBDD]"
                  }`}
                >
                  <CloudSun className="w-3.5 h-3.5" />
                  Live NWP Forecast
                </button>
                <button
                  onClick={() => setMode("scenario_replay")}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs transition-colors ${
                    mode === "scenario_replay"
                      ? "bg-[#F2C6D2] text-[#151622] font-semibold"
                      : "text-[#AFA9C4] hover:text-[#F5EBDD]"
                  }`}
                >
                  <Sliders className="w-3.5 h-3.5" />
                  Scenario Replay
                </button>
              </div>
            </div>
          </div>

          <button
            onClick={handleRunInference}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bg-[#C9B8E8] hover:bg-[#F2C6D2] text-[#151622] transition-colors disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {running
              ? "Running Model..."
              : mode === "live_forecast"
              ? `Run ${horizonHours}h Live Forecast`
              : `Run ${horizonHours}h Scenario Replay`}
          </button>
        </div>

        {mode === "scenario_replay" && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-3.5 border-t border-[#2E3042]">
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-[#AFA9C4]">Scenario 2m Temperature</span>
                <span className="font-mono text-[#D9A45B]">{tempOverride}°C</span>
              </div>
              <input
                type="range"
                min={10}
                max={48}
                step={0.5}
                value={tempOverride}
                onChange={(e) => setTempOverride(Number(e.target.value))}
                className="w-full accent-[#F2C6D2]"
              />
            </div>
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-[#AFA9C4]">Scenario Relative Humidity</span>
                <span className="font-mono text-[#C9B8E8]">{rhOverride}%</span>
              </div>
              <input
                type="range"
                min={8}
                max={95}
                step={1}
                value={rhOverride}
                onChange={(e) => setRhOverride(Number(e.target.value))}
                className="w-full accent-[#C9B8E8]"
              />
            </div>
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-[#AFA9C4]">Scenario 10m Wind Speed</span>
                <span className="font-mono text-[#F2C6D2]">{windOverride} m/s</span>
              </div>
              <input
                type="range"
                min={0.5}
                max={25}
                step={0.5}
                value={windOverride}
                onChange={(e) => setWindOverride(Number(e.target.value))}
                className="w-full accent-[#F2C6D2]"
              />
            </div>
          </div>
        )}

        {forecastError && (
          <div className="rounded-xl bg-[#D97985]/12 border border-[#D97985]/45 p-3 text-xs text-[#F5EBDD]">
            <strong className="text-[#D97985]">Live Forecast Disabled / Unavailable:</strong> {forecastError}
          </div>
        )}
      </div>

      {prediction && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-5 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-base font-bold text-[#F5EBDD]">
                  {prediction.region_name} ({prediction.region_code})
                </h3>
                <p className="text-xs text-[#AFA9C4]">{prediction.bioclimatic_zone}</p>
              </div>
              <RiskBadge category={prediction.risk_category} />
            </div>

            <div className="p-4 rounded-xl bg-[#151622] border border-[#2E3042]">
              <div className="flex items-baseline justify-between">
                <span className="text-[11px] uppercase tracking-wider text-[#AFA9C4]">
                  Calibrated Occurrence Risk ({prediction.horizon_hours}h)
                </span>
                <span className="text-3xl font-bold font-mono tabular-nums text-[#F5EBDD]">
                  {(prediction.probability * 100).toFixed(1)}%
                </span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-[#20212D] mt-3 overflow-hidden">
                <div
                  className="h-full rounded-full transition-all duration-500"
                  style={{
                    width: `${Math.min(100, prediction.probability * 100)}%`,
                    background:
                      prediction.probability >= 0.8
                        ? "#D97985"
                        : prediction.probability >= 0.35
                        ? "#D9A45B"
                        : "#C9B8E8",
                  }}
                />
              </div>
              <div className="flex flex-wrap justify-between gap-2 text-[11px] text-[#AFA9C4] mt-2 font-mono">
                <span>Uncertainty: ±{(prediction.uncertainty_margin * 100).toFixed(1)}%</span>
                <span>Confidence: {(prediction.confidence_score * 100).toFixed(0)}%</span>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
              <div className="p-3 rounded-xl bg-[#151622] border border-[#2E3042] min-w-0">
                <span className="text-[10px] text-[#AFA9C4] block">Active Model</span>
                <span className="font-mono text-[#C9B8E8] break-words">
                  {prediction.model_algorithm} · {prediction.model_version}
                </span>
              </div>
              <div className="p-3 rounded-xl bg-[#151622] border border-[#2E3042] min-w-0">
                <span className="text-[10px] text-[#AFA9C4] block">Calibration</span>
                <span
                  title={prediction.calibration_method || "platt_sigmoid"}
                  className="font-mono text-[#F5EBDD] break-words"
                >
                  {prediction.calibration_method?.includes("platt") ? "Platt Sigmoid" : prediction.calibration_method || "Platt Sigmoid"}
                </span>
              </div>
              <div className="sm:col-span-2 p-3 rounded-xl bg-[#151622] border border-[#2E3042] flex flex-wrap items-center justify-between gap-2">
                <span className="text-[10px] text-[#AFA9C4]">Meteorological Basis</span>
                <DataOriginBadge origin={prediction.data_origin} />
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-[#D9A45B]/10 border border-[#D9A45B]/30 text-[11px] text-[#F5EBDD] leading-relaxed">
              {prediction.limitations_note}
            </div>
          </div>

          <div className="lg:col-span-7 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 flex flex-col">
            <div className="flex items-center justify-between mb-3">
              <div>
                <h3 className="text-sm font-semibold text-[#F5EBDD] flex items-center gap-2">
                  <BrainCircuit className="w-4 h-4 text-[#C9B8E8]" />
                  SHAP Local Feature Attribution
                  <MetricTooltip text="SHAP values quantify each environmental feature's contribution to the uncalibrated log-odds score prior to Platt scaling. Correlations do not prove physical causation." />
                </h3>
                <p className="text-[11px] text-[#AFA9C4] mt-0.5">
                  Muted amber / soft crimson bars elevate risk; soft lavender bars reduce estimated risk.
                </p>
              </div>
              <Sparkles className="w-4 h-4 text-[#F2C6D2]" />
            </div>

            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={shapChartData} layout="vertical" margin={{ left: 8, right: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" horizontal={false} />
                  <XAxis type="number" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                  <YAxis dataKey="name" type="category" width={165} stroke="#AFA9C4" tick={{ fontSize: 11, fill: "#F5EBDD" }} />
                  <ReferenceLine x={0} stroke="#AFA9C4" strokeOpacity={0.5} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#151622",
                      borderColor: "#2E3042",
                      color: "#F5EBDD",
                      fontSize: "11px",
                      borderRadius: "10px",
                    }}
                    formatter={(val: number, _name, props) => [
                      `${val >= 0 ? "+" : ""}${val.toFixed(4)} (obs=${props.payload.val})`,
                      props.payload.name,
                    ]}
                  />
                  <Bar dataKey="shap" radius={[0, 4, 4, 0]}>
                    {shapChartData.map((entry, i) => (
                      <Cell key={i} fill={entry.shap >= 0 ? "#D9A45B" : "#C9B8E8"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2 mt-3 pt-3.5 border-t border-[#2E3042]">
              {[
                ["Temp", `${prediction.features_snapshot.temperature_c?.toFixed(1)}°C`],
                ["RH", `${prediction.features_snapshot.relative_humidity_pct?.toFixed(0)}%`],
                ["Wind", `${prediction.features_snapshot.wind_speed_ms?.toFixed(1)} m/s`],
                ["VPD", `${prediction.features_snapshot.vpd_kpa?.toFixed(2)} kPa`],
                ["Soil", `${prediction.features_snapshot.soil_moisture_m3m3?.toFixed(2)}`],
                ["Forest", `${prediction.features_snapshot.forest_cover_pct?.toFixed(0)}%`],
              ].map(([k, v]) => (
                <div key={k} className="p-2.5 rounded-xl bg-[#151622] border border-[#2E3042] text-center">
                  <span className="block text-[10px] text-[#AFA9C4]">{k}</span>
                  <span className="text-xs font-mono font-semibold text-[#F5EBDD]">{v}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
