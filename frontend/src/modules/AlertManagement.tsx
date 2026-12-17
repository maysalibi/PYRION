import React, { useEffect, useState } from "react";
import { AlertTriangle, Bell, Check, Settings2, Sliders } from "lucide-react";
import { pyrionApi } from "../api/client";
import { DataOriginBadge, RiskBadge } from "../components/Badges";
import { SelectField } from "../components/SelectField";
import type { AlertItem, AlertRuleItem, NotificationPreferencesItem, UserProfile } from "../types/pyrion";

interface Props {
  user: UserProfile | null;
  onRequireAuth: () => void;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const AlertManagement: React.FC<Props> = ({ user, onRequireAuth, onNotify }) => {
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [rules, setRules] = useState<AlertRuleItem[]>([]);
  const [prefs, setPrefs] = useState<NotificationPreferencesItem | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [severityFilter, setSeverityFilter] = useState<string>("");
  const [ackNotes, setAckNotes] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const [aRes, rRes] = await Promise.all([
        pyrionApi.getAlerts(statusFilter || undefined, severityFilter || undefined),
        pyrionApi.getAlertRules(),
      ]);
      setAlerts(aRes);
      setRules(rRes);
      if (user) {
        try {
          setPrefs(await pyrionApi.getNotificationPreferences());
        } catch {
          setPrefs(null);
        }
      }
    } catch (err) {
      onNotify("error", "Alert Feed Load Failed", err instanceof Error ? err.message : undefined);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [statusFilter, severityFilter, user?.id]);

  const handleAck = async (alertId: number, status: "acknowledged" | "resolved") => {
    if (!user || user.role === "viewer") {
      onRequireAuth();
      return;
    }
    try {
      await pyrionApi.acknowledgeAlert(alertId, status, ackNotes[alertId]);
      onNotify("success", `Alert ${status}`, `Alert #${alertId} marked as ${status}.`);
      load();
    } catch (err) {
      onNotify("error", "Alert Update Failed", err instanceof Error ? err.message : undefined);
    }
  };

  const handleRuleUpdate = async (rule: AlertRuleItem, patch: Partial<AlertRuleItem>) => {
    if (!user || user.role === "viewer") {
      onRequireAuth();
      return;
    }
    try {
      const updated = await pyrionApi.updateAlertRule(rule.id, patch);
      setRules((prev) => prev.map((r) => (r.id === rule.id ? updated : r)));
      onNotify("success", "Alert Rule Updated", `${updated.name} saved.`);
    } catch (err) {
      onNotify("error", "Rule Update Failed", err instanceof Error ? err.message : undefined);
    }
  };

  const handlePrefsUpdate = async (patch: Partial<NotificationPreferencesItem>) => {
    if (!user) {
      onRequireAuth();
      return;
    }
    if (!prefs) return;
    const next = {
      in_app_enabled: patch.in_app_enabled ?? prefs.in_app_enabled,
      min_severity: patch.min_severity ?? prefs.min_severity,
      digest_frequency: patch.digest_frequency ?? prefs.digest_frequency,
    };
    try {
      const updated = await pyrionApi.updateNotificationPreferences(next);
      setPrefs({ ...prefs, ...updated });
      onNotify("success", "Notification Preferences Saved");
    } catch (err) {
      onNotify("error", "Preferences Save Failed", err instanceof Error ? err.message : undefined);
    }
  };

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 text-xs text-[#F5EBDD]">
          <Bell className="w-4 h-4 text-[#D9A45B] shrink-0" />
          <span>
            In-app persistent alerting is active. External email/push dispatch is <strong>not configured</strong> (disabled until SMTP/push gateways are provisioned).
          </span>
        </div>
        <div className="flex items-center gap-2.5">
          <SelectField value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            <option value="active">Active Only</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
          </SelectField>
          <SelectField value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}>
            <option value="">All Severities</option>
            <option value="Moderate">Moderate</option>
            <option value="High">High</option>
            <option value="Extreme">Extreme</option>
          </SelectField>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-7 space-y-3">
          <h3 className="text-sm font-semibold text-[#F5EBDD]">Alert History ({alerts.length})</h3>
          {loading ? (
            <div className="h-48 rounded-2xl bg-[#20212D] border border-[#2E3042] animate-pulse" />
          ) : alerts.length === 0 ? (
            <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-8 text-center text-xs text-[#AFA9C4]">
              No active or historical alerts match the selected filters. Alerts are emitted automatically when live NWP forecast predictions cross rule thresholds.
            </div>
          ) : (
            alerts.map((a) => (
              <div key={a.id} className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-4 space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <AlertTriangle className="w-4 h-4 text-[#D97985]" />
                      <span className="text-xs font-semibold text-[#F5EBDD]">{a.title}</span>
                    </div>
                    <p className="text-[11px] text-[#AFA9C4] mt-1">{a.message}</p>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0">
                    <RiskBadge category={a.severity} />
                    <span className="text-[10px] font-mono uppercase text-[#AFA9C4]">{a.status}</span>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#2E3042]">
                  <div className="flex items-center gap-2">
                    <DataOriginBadge origin={a.data_origin} />
                    <span className="text-[10px] font-mono text-[#AFA9C4]">
                      {new Date(a.created_at).toLocaleString()}
                    </span>
                  </div>

                  {a.status === "active" ? (
                    <div className="flex items-center gap-2">
                      <input
                        type="text"
                        placeholder="Operator note..."
                        value={ackNotes[a.id] || ""}
                        onChange={(e) => setAckNotes((p) => ({ ...p, [a.id]: e.target.value }))}
                        className="px-2.5 py-1.5 rounded-lg bg-[#151622] border border-[#2E3042] text-[11px] text-[#F5EBDD] w-36"
                      />
                      <button
                        onClick={() => handleAck(a.id, "acknowledged")}
                        className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#C9B8E8]/15 hover:bg-[#C9B8E8]/25 text-[#C9B8E8] border border-[#C9B8E8]/40 text-[11px] font-medium"
                      >
                        <Check className="w-3 h-3" /> Acknowledge
                      </button>
                    </div>
                  ) : (
                    <span className="text-[10px] text-[#C9B8E8]">
                      {a.status} by {a.acknowledged_by}
                    </span>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        <div className="lg:col-span-5 space-y-4">
          <div className="space-y-3">
            <h3 className="text-sm font-semibold text-[#F5EBDD] flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[#C9B8E8]" />
              Threshold Rules Configuration
            </h3>
            {rules.map((rule) => (
              <div key={rule.id} className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-xs font-semibold text-[#F5EBDD]">{rule.name}</p>
                    <p className="text-[10px] font-mono text-[#AFA9C4]">Horizon: {rule.horizon_hours}h</p>
                  </div>
                  <label className="flex items-center gap-1.5 text-xs text-[#F5EBDD] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={rule.is_enabled}
                      onChange={(e) => handleRuleUpdate(rule, { is_enabled: e.target.checked })}
                      className="accent-[#C9B8E8]"
                    />
                    Enabled
                  </label>
                </div>
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-[#AFA9C4]">Probability Trigger Threshold</span>
                    <span className="font-mono text-[#D9A45B]">
                      {Math.round(rule.probability_threshold * 100)}%
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0.2}
                    max={0.95}
                    step={0.05}
                    value={rule.probability_threshold}
                    onChange={(e) =>
                      handleRuleUpdate(rule, { probability_threshold: Number(e.target.value) })
                    }
                    className="w-full accent-[#D9A45B]"
                  />
                </div>
              </div>
            ))}
          </div>

          <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-4 space-y-3">
            <h3 className="text-sm font-semibold text-[#F5EBDD] flex items-center gap-2">
              <Settings2 className="w-4 h-4 text-[#F2C6D2]" />
              Notification Preferences
            </h3>
            {prefs ? (
              <div className="space-y-3 text-xs">
                <label className="flex items-center justify-between text-[#F5EBDD]">
                  <span>In-App Alert Banner</span>
                  <input
                    type="checkbox"
                    checked={prefs.in_app_enabled}
                    onChange={(e) => handlePrefsUpdate({ in_app_enabled: e.target.checked })}
                    className="accent-[#C9B8E8]"
                  />
                </label>
                <div className="flex items-center justify-between">
                  <span className="text-[#AFA9C4]">Minimum Severity</span>
                  <SelectField
                    value={prefs.min_severity}
                    onChange={(e) =>
                      handlePrefsUpdate({ min_severity: e.target.value as "Moderate" | "High" | "Extreme" })
                    }
                  >
                    <option value="Moderate">Moderate</option>
                    <option value="High">High</option>
                    <option value="Extreme">Extreme</option>
                  </SelectField>
                </div>
                <p className="text-[11px] text-[#AFA9C4] pt-2 border-t border-[#2E3042]">
                  Email SMTP: Disabled · Web Push: Disabled
                </p>
              </div>
            ) : (
              <p className="text-xs text-[#AFA9C4]">
                Sign in as an operator or analyst to customize personal notification preferences.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
