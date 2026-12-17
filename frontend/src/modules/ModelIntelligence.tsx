import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, PlayCircle } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { pyrionApi } from "../api/client";
import { MetricTooltip } from "../components/Badges";
import { ConfirmDialog } from "../components/Feedback";
import type { MLModelItem, RiskPredictionItem, UserProfile } from "../types/pyrion";

interface Props {
  horizonHours: 24 | 48 | 72;
  onHorizonChange: (h: 24 | 48 | 72) => void;
  user: UserProfile | null;
  onRequireAuth: () => void;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const ModelIntelligence: React.FC<Props> = ({
  horizonHours,
  onHorizonChange,
  user,
  onRequireAuth,
  onNotify,
}) => {
  const [models, setModels] = useState<MLModelItem[]>([]);
  const [selectedModel, setSelectedModel] = useState<MLModelItem | null>(null);
  const [history, setHistory] = useState<RiskPredictionItem[]>([]);
  const [confirmRetrain, setConfirmRetrain] = useState(false);
  const [training, setTraining] = useState(false);

  const load = async () => {
    try {
      const [mRes, hRes] = await Promise.all([
        pyrionApi.getModels(horizonHours),
        pyrionApi.getPredictionHistory(undefined, horizonHours),
      ]);
      setModels(mRes);
      const active = mRes.find((m) => m.is_active) || mRes[0] || null;
      setSelectedModel(active);
      setHistory(hRes);
    } catch (err) {
      onNotify("error", "Model Registry Load Failed", err instanceof Error ? err.message : undefined);
    }
  };

  useEffect(() => {
    load();
  }, [horizonHours]);

  const handleRetrain = async () => {
    setConfirmRetrain(false);
    if (!user || user.role !== "admin") {
      onRequireAuth();
      return;
    }
    setTraining(true);
    try {
      const res = await pyrionApi.trainModels([horizonHours]);
      onNotify("success", "Models Retrained", `Updated ${res.trained_models.length} calibrated models for ${horizonHours}h.`);
      load();
    } catch (err) {
      onNotify("error", "Retraining Failed", err instanceof Error ? err.message : undefined);
    } finally {
      setTraining(false);
    }
  };

  const handleActivate = async (modelId: number) => {
    if (!user || user.role !== "admin") {
      onRequireAuth();
      return;
    }
    try {
      await pyrionApi.activateModel(modelId);
      onNotify("success", "Champion Model Updated");
      load();
    } catch (err) {
      onNotify("error", "Activation Failed", err instanceof Error ? err.message : undefined);
    }
  };

  const shapTop = selectedModel
    ? Object.entries(selectedModel.shap_summary)
        .slice(0, 10)
        .map(([feature, importance]) => ({ feature, importance }))
    : [];

  const cm = selectedModel?.metrics.confusion_matrix || [
    [0, 0],
    [0, 0],
  ];

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Cpu className="w-5 h-5 text-[#C9B8E8]" />
          <div className="inline-flex rounded-lg bg-[#151622] border border-[#2E3042] p-0.5">
            {([24, 48, 72] as const).map((h) => (
              <button
                key={h}
                onClick={() => onHorizonChange(h)}
                className={`px-3 py-1 rounded-md text-xs font-mono transition-colors ${
                  horizonHours === h ? "bg-[#C9B8E8] text-[#151622] font-semibold" : "text-[#AFA9C4] hover:text-[#F5EBDD]"
                }`}
              >
                {h}h Horizon
              </button>
            ))}
          </div>
        </div>
        <button
          onClick={() => setConfirmRetrain(true)}
          disabled={training}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold bg-[#C9B8E8] hover:bg-[#F2C6D2] text-[#151622] transition-colors"
        >
          <PlayCircle className="w-3.5 h-3.5" />
          {training ? "Training Pipeline Running..." : `Retrain ${horizonHours}h Models`}
        </button>
      </div>

      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
        <h3 className="text-sm font-semibold text-[#F5EBDD] mb-3">
          Candidate Models — Embargoed Temporal Holdout &amp; Within-Train Spatial Group CV ({horizonHours}h)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[10px] uppercase text-[#AFA9C4] border-b border-[#2E3042]">
              <tr>
                <th className="py-2">Model</th>
                <th className="py-2">Version</th>
                <th className="py-2 text-right">
                  ROC-AUC
                  <MetricTooltip text="Area under the ROC curve on the embargoed chronological holdout test window." />
                </th>
                <th className="py-2 text-right">
                  PR-AUC
                  <MetricTooltip text="Precision-Recall AUC; critical for imbalanced wildfire occurrence datasets." />
                </th>
                <th className="py-2 text-right">
                  Brier
                  <MetricTooltip text="Mean squared error of Platt-calibrated probabilities (lower is better calibrated)." />
                </th>
                <th className="py-2 text-right">
                  ECE
                  <MetricTooltip text="Expected Calibration Error over quantile bins." />
                </th>
                <th className="py-2 text-right">Spatial CV AUC</th>
                <th className="py-2 text-right">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#2E3042]/70">
              {models.map((m) => (
                <tr
                  key={m.id}
                  onClick={() => setSelectedModel(m)}
                  className={`cursor-pointer hover:bg-[#151622]/70 ${
                    selectedModel?.id === m.id ? "bg-[#151622]" : ""
                  }`}
                >
                  <td className="py-2.5 font-medium text-[#F5EBDD]">{m.model_name}</td>
                  <td className="py-2.5 font-mono text-[#AFA9C4]">{m.version}</td>
                  <td className="py-2.5 text-right font-mono text-[#C9B8E8]">{m.metrics.roc_auc.toFixed(3)}</td>
                  <td className="py-2.5 text-right font-mono text-[#F2C6D2]">{m.metrics.pr_auc.toFixed(3)}</td>
                  <td className="py-2.5 text-right font-mono text-[#F5EBDD]">{m.metrics.brier_score.toFixed(3)}</td>
                  <td className="py-2.5 text-right font-mono text-[#F5EBDD]">
                    {m.metrics.ece !== undefined ? m.metrics.ece.toFixed(3) : "—"}
                  </td>
                  <td className="py-2.5 text-right font-mono text-[#AFA9C4]">
                    {m.metrics.spatial_cv_roc_auc !== null && m.metrics.spatial_cv_roc_auc !== undefined
                      ? m.metrics.spatial_cv_roc_auc.toFixed(3)
                      : "N/A"}
                  </td>
                  <td className="py-2.5 text-right">
                    {m.is_active ? (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-[#C9B8E8]/15 text-[#C9B8E8] border border-[#C9B8E8]/40 text-[10px]">
                        <CheckCircle2 className="w-3 h-3" /> Active
                      </span>
                    ) : (
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          handleActivate(m.id);
                        }}
                        className="px-2.5 py-0.5 rounded-md bg-[#151622] hover:bg-[#272836] text-[#F5EBDD] border border-[#2E3042] text-[10px]"
                      >
                        Activate
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {selectedModel && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-6 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
            <h3 className="text-sm font-semibold text-[#F5EBDD] mb-1">
              Global SHAP Mean |Attribution| — {selectedModel.algorithm}
            </h3>
            <p className="text-[11px] text-[#AFA9C4] mb-3">{selectedModel.dataset_provenance}</p>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={shapTop} layout="vertical" margin={{ left: 10 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" horizontal={false} />
                  <XAxis type="number" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                  <YAxis dataKey="feature" type="category" width={135} stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#F5EBDD" }} />
                  <Tooltip contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }} />
                  <Bar dataKey="importance" fill="#C9B8E8" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="lg:col-span-6 space-y-4">
            <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
              <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2">
                Platt Calibration Reliability Curve
              </h3>
              <div className="h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={selectedModel.metrics.calibration_bins}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#2E3042" />
                    <XAxis dataKey="mean_predicted" stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <YAxis stroke="#AFA9C4" tick={{ fontSize: 10, fill: "#AFA9C4" }} />
                    <Tooltip contentStyle={{ backgroundColor: "#151622", borderColor: "#2E3042", color: "#F5EBDD", fontSize: "11px" }} />
                    <Line type="monotone" dataKey="ideal" name="Ideal Diagonal" stroke="#AFA9C4" strokeDasharray="4 4" dot={false} />
                    <Line type="monotone" dataKey="fraction_positive" name="Observed Fire Rate" stroke="#F2C6D2" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
              <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2">Holdout Confusion Matrix</h3>
              <div className="grid grid-cols-2 gap-2.5 text-center font-mono text-xs">
                <div className="p-3 rounded-xl bg-[#151622] border border-[#2E3042]">
                  <span className="text-[10px] text-[#AFA9C4] block">True Negatives</span>
                  <span className="text-base font-bold text-[#C9B8E8]">{cm[0]?.[0] ?? 0}</span>
                </div>
                <div className="p-3 rounded-xl bg-[#151622] border border-[#2E3042]">
                  <span className="text-[10px] text-[#AFA9C4] block">False Positives</span>
                  <span className="text-base font-bold text-[#D9A45B]">{cm[0]?.[1] ?? 0}</span>
                </div>
                <div className="p-3 rounded-xl bg-[#151622] border border-[#2E3042]">
                  <span className="text-[10px] text-[#AFA9C4] block">False Negatives</span>
                  <span className="text-base font-bold text-[#D97985]">{cm[1]?.[0] ?? 0}</span>
                </div>
                <div className="p-3 rounded-xl bg-[#151622] border border-[#2E3042]">
                  <span className="text-[10px] text-[#AFA9C4] block">True Positives</span>
                  <span className="text-base font-bold text-[#F2C6D2]">{cm[1]?.[1] ?? 0}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
        <h3 className="text-sm font-semibold text-[#F5EBDD] mb-2">Recent Prediction Inference Log</h3>
        <div className="overflow-x-auto max-h-48 overflow-y-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-[10px] uppercase text-[#AFA9C4] border-b border-[#2E3042]">
              <tr>
                <th className="py-1.5">Timestamp</th>
                <th className="py-1.5">Governorate</th>
                <th className="py-1.5">Basis</th>
                <th className="py-1.5">Model</th>
                <th className="py-1.5 text-right">Probability</th>
                <th className="py-1.5 text-right">Category</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#2E3042]/70">
              {history.slice(0, 15).map((p) => (
                <tr key={p.id}>
                  <td className="py-2 font-mono text-[#AFA9C4]">{new Date(p.predicted_at).toLocaleString()}</td>
                  <td className="py-2 text-[#F5EBDD]">{p.region_name}</td>
                  <td className="py-2 font-mono text-[#F2C6D2]">{p.weather_basis || p.data_origin}</td>
                  <td className="py-2 font-mono text-[#C9B8E8]">{p.model_algorithm}</td>
                  <td className="py-2 text-right font-mono text-[#F5EBDD]">{(p.probability * 100).toFixed(1)}%</td>
                  <td className="py-2 text-right font-semibold text-[#D9A45B]">{p.risk_category}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <ConfirmDialog
        open={confirmRetrain}
        title={`Retrain ${horizonHours}h Models?`}
        description="This executes the 10-stage leak-free embargoed pipeline and trains Logistic Regression, Random Forest, and XGBoost models with Platt calibration on the current database."
        confirmLabel="Run Training Pipeline"
        onConfirm={handleRetrain}
        onCancel={() => setConfirmRetrain(false)}
      />
    </div>
  );
};
