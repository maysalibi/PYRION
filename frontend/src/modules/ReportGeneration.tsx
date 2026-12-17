import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { pyrionApi } from "../api/client";
import { DataOriginBadge } from "../components/Badges";
import { SelectField } from "../components/SelectField";
import type { GeneratedReportItem, RegionItem } from "../types/pyrion";

interface Props {
  regions: RegionItem[];
  selectedRegionId?: number;
  horizonHours: 24 | 48 | 72;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const ReportGeneration: React.FC<Props> = ({
  regions,
  selectedRegionId,
  horizonHours,
  onNotify,
}) => {
  const today = new Date().toISOString().slice(0, 10);
  const thirtyAgo = new Date(Date.now() - 30 * 86400 * 1000).toISOString().slice(0, 10);

  const [title, setTitle] = useState("");
  const [regionId, setRegionId] = useState<number | undefined>(selectedRegionId);
  const [periodStart, setPeriodStart] = useState(thirtyAgo);
  const [periodEnd, setPeriodEnd] = useState(today);
  const [horizon, setHorizon] = useState<24 | 48 | 72>(horizonHours);
  const [format, setFormat] = useState<"pdf" | "csv">("pdf");
  const [generating, setGenerating] = useState(false);
  const [reports, setReports] = useState<GeneratedReportItem[]>([]);

  const loadReports = async () => {
    try {
      setReports(await pyrionApi.getReports());
    } catch (err) {
      onNotify("error", "Failed to load reports archive", err instanceof Error ? err.message : undefined);
    }
  };

  useEffect(() => {
    loadReports();
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    try {
      const created = await pyrionApi.generateReport({
        title: title.trim() || undefined,
        region_id: regionId,
        period_start: periodStart,
        period_end: periodEnd,
        horizon_hours: horizon,
        format,
      });
      onNotify("success", "Intelligence Report Ready", `Generated ${created.format.toUpperCase()} report.`);
      loadReports();
    } catch (err) {
      onNotify("error", "Report Generation Failed", err instanceof Error ? err.message : undefined);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      <form
        onSubmit={handleGenerate}
        className="lg:col-span-5 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 space-y-4"
      >
        <div>
          <h3 className="text-sm font-semibold text-[#F5EBDD]">Generate Wildfire Intelligence Report</h3>
          <p className="text-[11px] text-[#AFA9C4] mt-0.5">
            Exports environmental indicators, satellite observations, SHAP attributions, provenance, and scientific caveats.
          </p>
        </div>

        <div>
          <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Report Title (Optional)</label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Kroumirie Weekly Wildfire Briefing"
            className="w-full px-3 py-2 rounded-lg bg-[#151622] border border-[#2E3042] text-xs text-[#F5EBDD] focus:outline-none focus:border-[#C9B8E8]"
          />
        </div>

        <div>
          <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Geographical Scope</label>
          <SelectField
            wrapperClassName="w-full"
            className="w-full"
            value={regionId ?? ""}
            onChange={(e) => setRegionId(e.target.value ? Number(e.target.value) : undefined)}
          >
            <option value="">All Tunisia (24 Governorates)</option>
            {regions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} ({r.code})
              </option>
            ))}
          </SelectField>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Start Date</label>
            <input
              type="date"
              required
              value={periodStart}
              onChange={(e) => setPeriodStart(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[#151622] border border-[#2E3042] text-xs text-[#F5EBDD]"
            />
          </div>
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">End Date</label>
            <input
              type="date"
              required
              value={periodEnd}
              onChange={(e) => setPeriodEnd(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-[#151622] border border-[#2E3042] text-xs text-[#F5EBDD]"
            />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Model Horizon</label>
            <SelectField
              wrapperClassName="w-full"
              className="w-full"
              value={horizon}
              onChange={(e) => setHorizon(Number(e.target.value) as 24 | 48 | 72)}
            >
              <option value={24}>24 Hours</option>
              <option value={48}>48 Hours</option>
              <option value={72}>72 Hours</option>
            </SelectField>
          </div>
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Export Format</label>
            <SelectField
              wrapperClassName="w-full"
              className="w-full"
              value={format}
              onChange={(e) => setFormat(e.target.value as "pdf" | "csv")}
            >
              <option value="pdf">PDF Executive Briefing</option>
              <option value="csv">CSV Structured Dataset</option>
            </SelectField>
          </div>
        </div>

        <button
          type="submit"
          disabled={generating}
          className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#C9B8E8] hover:bg-[#F2C6D2] text-[#151622] transition-colors disabled:opacity-50"
        >
          {generating ? "Generating Export..." : `Generate ${format.toUpperCase()} Report`}
        </button>
      </form>

      <div className="lg:col-span-7 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
        <h3 className="text-sm font-semibold text-[#F5EBDD] mb-3">Generated Reports Archive ({reports.length})</h3>
        {reports.length === 0 ? (
          <div className="py-12 text-center text-xs text-[#AFA9C4]">
            No reports generated yet. Use the report builder form to export a PDF or CSV report.
          </div>
        ) : (
          <div className="space-y-2.5 max-h-[420px] overflow-y-auto">
            {reports.map((rep) => (
              <div
                key={rep.id}
                className="p-3.5 rounded-xl bg-[#151622] border border-[#2E3042] flex flex-wrap items-center justify-between gap-3"
              >
                <div className="flex items-start gap-2.5">
                  {rep.format === "pdf" ? (
                    <FileText className="w-4 h-4 text-[#F2C6D2] mt-0.5 shrink-0" />
                  ) : (
                    <FileSpreadsheet className="w-4 h-4 text-[#C9B8E8] mt-0.5 shrink-0" />
                  )}
                  <div>
                    <p className="text-xs font-semibold text-[#F5EBDD]">{rep.title}</p>
                    <div className="flex flex-wrap items-center gap-2 mt-1">
                      <span className="text-[10px] font-mono text-[#AFA9C4]">
                        {rep.period_start} → {rep.period_end} ({rep.horizon_hours}h)
                      </span>
                      <DataOriginBadge origin={rep.data_origin} />
                    </div>
                  </div>
                </div>
                <a
                  href={rep.download_url}
                  download
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-[#20212D] hover:bg-[#272836] text-[#C9B8E8] border border-[#2E3042]"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download {rep.format.toUpperCase()}
                </a>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
