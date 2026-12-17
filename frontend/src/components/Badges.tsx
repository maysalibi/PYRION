import React from "react";
import { HelpCircle } from "lucide-react";
import type { RiskCategory } from "../types/pyrion";

export const RISK_COLORS: Record<RiskCategory, string> = {
  "Very Low": "#AFA9C4",
  Low: "#C9B8E8",
  Moderate: "#D9A45B",
  High: "#D98A5B",
  Extreme: "#D97985",
  "Forecast Unavailable": "#2E3042",
};

export const RiskBadge: React.FC<{ category: string }> = ({ category }) => {
  const styles: Record<string, string> = {
    "Very Low": "bg-[#AFA9C4]/10 text-[#AFA9C4] border-[#AFA9C4]/30",
    Low: "bg-[#C9B8E8]/12 text-[#C9B8E8] border-[#C9B8E8]/35",
    Moderate: "bg-[#D9A45B]/15 text-[#D9A45B] border-[#D9A45B]/45",
    High: "bg-[#D9A45B]/20 text-[#F5EBDD] border-[#D9A45B]/65",
    Extreme: "bg-[#D97985]/20 text-[#F5EBDD] border-[#D97985]/70",
    "Forecast Unavailable": "bg-[#20212D] text-[#AFA9C4] border-[#2E3042]",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[10px] font-semibold border uppercase tracking-wider whitespace-nowrap ${
        styles[category] || "bg-[#20212D] text-[#AFA9C4] border-[#2E3042]"
      }`}
    >
      {category}
    </span>
  );
};

export const DataOriginBadge: React.FC<{ origin: string }> = ({ origin }) => {
  const isScenario = origin.includes("scenario");
  const isSim = origin.includes("simulated") || origin.includes("demo");
  const isUpload = origin.includes("upload");
  const isForecast = origin.includes("real_forecast");

  if (isScenario) {
    return (
      <span
        title="Explicit non-forecast scenario simulation run over historical baseline meteorology."
        className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[10px] font-mono uppercase tracking-wider bg-[#F2C6D2]/12 text-[#F2C6D2] border border-[#F2C6D2]/35 whitespace-nowrap"
      >
        <span className="w-1.5 h-1.5 rounded-full bg-[#F2C6D2]" />
        Scenario Replay (Non-Forecast)
      </span>
    );
  }
  if (isForecast) {
    return (
      <span
        title="Driven by live Open-Meteo NWP meteorological forecast (ECMWF/ICON/GFS)."
        className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[10px] font-mono uppercase tracking-wider bg-[#C9B8E8]/15 text-[#C9B8E8] border border-[#C9B8E8]/40 whitespace-nowrap"
      >
        <span className="w-1.5 h-1.5 rounded-full bg-[#C9B8E8]" />
        Live NWP Forecast
      </span>
    );
  }
  if (isSim) {
    return (
      <span
        title="Deterministic demonstration data generated for evaluation when live API keys are absent."
        className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[10px] font-mono uppercase tracking-wider bg-[#D9A45B]/12 text-[#D9A45B] border border-[#D9A45B]/35 whitespace-nowrap"
      >
        <span className="w-1.5 h-1.5 rounded-full bg-[#D9A45B]" />
        Simulated Demo Data
      </span>
    );
  }
  if (isUpload) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[10px] font-mono uppercase tracking-wider bg-[#F2C6D2]/12 text-[#F2C6D2] border border-[#F2C6D2]/35 whitespace-nowrap">
        <span className="w-1.5 h-1.5 rounded-full bg-[#F2C6D2]" />
        Uploaded Archive
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-md text-[10px] font-mono uppercase tracking-wider bg-[#C9B8E8]/15 text-[#F5EBDD] border border-[#C9B8E8]/40 whitespace-nowrap">
      <span className="w-1.5 h-1.5 rounded-full bg-[#C9B8E8]" />
      Real Observation
    </span>
  );
};

export const MetricTooltip: React.FC<{ text: string }> = ({ text }) => (
  <span className="group relative inline-flex items-center ml-1 cursor-help">
    <HelpCircle className="w-3.5 h-3.5 text-[#AFA9C4] hover:text-[#C9B8E8] transition-colors" />
    <span className="pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 w-64 p-2.5 rounded-lg bg-[#151622] border border-[#2E3042] text-[11px] leading-relaxed text-[#F5EBDD] shadow-2xl z-50 normal-case font-normal">
      {text}
    </span>
  </span>
);
