import React, { useEffect, useState } from "react";
import { CheckCircle, Eye, Filter, Flame, Satellite, ShieldAlert } from "lucide-react";
import { pyrionApi } from "../api/client";
import { DataOriginBadge } from "../components/Badges";
import { SelectField } from "../components/SelectField";
import type { FireObservation, RegionItem, UserProfile } from "../types/pyrion";

interface Props {
  regions: RegionItem[];
  selectedRegionId?: number;
  user: UserProfile | null;
  onRequireAuth: () => void;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const LiveFireMonitoring: React.FC<Props> = ({
  regions,
  selectedRegionId,
  user,
  onRequireAuth,
  onNotify,
}) => {
  const [days, setDays] = useState(30);
  const [regionFilter, setRegionFilter] = useState<number | undefined>(selectedRegionId);
  const [minConf, setMinConf] = useState(0);
  const [includeFiltered, setIncludeFiltered] = useState(false);
  const [fires, setFires] = useState<FireObservation[]>([]);
  const [clusters, setClusters] = useState<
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
  >([]);
  const [selectedFire, setSelectedFire] = useState<FireObservation | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setRegionFilter(selectedRegionId);
  }, [selectedRegionId]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [fireRes, clusterRes] = await Promise.all([
        pyrionApi.getActiveFires({
          days,
          regionId: regionFilter,
          minConfidence: minConf,
          includeFiltered,
        }),
        pyrionApi.getFireClusters(days),
      ]);
      setFires(fireRes.items);
      setClusters(clusterRes);
      if (fireRes.items.length > 0) {
        setSelectedFire((prev) =>
          prev && fireRes.items.some((x) => x.id === prev.id) ? prev : fireRes.items[0]
        );
      } else {
        setSelectedFire(null);
      }
    } catch (err) {
      onNotify("error", "Fire Monitoring Load Failed", err instanceof Error ? err.message : undefined);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [days, regionFilter, minConf, includeFiltered]);

  const handleConfirmToggle = async (obs: FireObservation) => {
    if (!user || user.role === "viewer") {
      onRequireAuth();
      return;
    }
    try {
      const res = await pyrionApi.confirmFireObservation(obs.id, !obs.is_confirmed_incident);
      setFires((prev) =>
        prev.map((f) => (f.id === obs.id ? { ...f, is_confirmed_incident: res.is_confirmed_incident } : f))
      );
      if (selectedFire?.id === obs.id) {
        setSelectedFire({ ...obs, is_confirmed_incident: res.is_confirmed_incident });
      }
      onNotify(
        "success",
        res.is_confirmed_incident ? "Marked as Confirmed Wildfire Incident" : "Reverted to Unconfirmed Anomaly"
      );
    } catch (err) {
      onNotify("error", "Update Failed", err instanceof Error ? err.message : undefined);
    }
  };

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-[#20212D] border border-[#D9A45B]/35 p-4 flex items-start gap-3">
        <Satellite className="w-5 h-5 text-[#C9B8E8] shrink-0 mt-0.5" />
        <div className="text-xs text-[#F5EBDD] leading-relaxed">
          <strong className="text-[#D9A45B]">Satellite Thermal Anomaly Protocol:</strong> NASA FIRMS VIIRS/MODIS points represent
          radiant heat detections at overpass time, <strong>not automatically confirmed wildfire ignitions</strong>. Known Tunisian
          industrial flare &amp; kiln complexes (El Borma, Gabès, Skhira) are flagged by the thermal filter.
        </div>
      </div>

      {/* Filters Bar */}
      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-4 flex flex-wrap items-end gap-4">
        <div>
          <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Lookback Window</label>
          <SelectField value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={7}>Last 7 Days</option>
            <option value={14}>Last 14 Days</option>
            <option value={30}>Last 30 Days</option>
            <option value={90}>Last 90 Days</option>
            <option value={365}>Last 365 Days</option>
          </SelectField>
        </div>
        <div>
          <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Governorate</label>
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
        </div>
        <div>
          <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">
            Min Confidence: <span className="font-mono text-[#C9B8E8]">{minConf}%</span>
          </label>
          <input
            type="range"
            min={0}
            max={90}
            step={10}
            value={minConf}
            onChange={(e) => setMinConf(Number(e.target.value))}
            className="w-36 accent-[#C9B8E8] mb-2"
          />
        </div>
        <label className="flex items-center gap-2 text-xs text-[#F5EBDD] cursor-pointer pb-2">
          <input
            type="checkbox"
            checked={includeFiltered}
            onChange={(e) => setIncludeFiltered(e.target.checked)}
            className="rounded border-[#2E3042] bg-[#151622] accent-[#C9B8E8]"
          />
          Include Filtered Non-Wildfire Sites
        </label>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-[#F5EBDD] flex items-center gap-2">
              <Flame className="w-4 h-4 text-[#D9A45B]" />
              Satellite Detections ({fires.length})
            </h3>
            <span className="text-[11px] text-[#AFA9C4] font-mono">
              {clusters.length} spatial clusters
            </span>
          </div>

          {loading ? (
            <div className="py-12 text-center text-xs text-[#AFA9C4]">Loading satellite observations...</div>
          ) : fires.length === 0 ? (
            <div className="py-12 text-center text-xs text-[#AFA9C4]">
              No satellite thermal anomalies match your current lookback/confidence filters. Try increasing the Lookback Window to 90 or 365 days.
            </div>
          ) : (
            <div className="overflow-x-auto max-h-[460px] overflow-y-auto">
              <table className="w-full text-xs text-left">
                <thead className="sticky top-0 bg-[#20212D] text-[10px] uppercase text-[#AFA9C4] border-b border-[#2E3042]">
                  <tr>
                    <th className="py-2 pr-2">Timestamp (UTC)</th>
                    <th className="py-2 pr-2">Region</th>
                    <th className="py-2 pr-2">Sensor</th>
                    <th className="py-2 pr-2">Conf.</th>
                    <th className="py-2 pr-2 text-right">FRP (MW)</th>
                    <th className="py-2 pr-2">Status / Filter</th>
                    <th className="py-2 text-right">Inspect</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#2E3042]/70">
                  {fires.map((f) => (
                    <tr
                      key={f.id}
                      onClick={() => setSelectedFire(f)}
                      className={`cursor-pointer hover:bg-[#151622]/70 ${
                        selectedFire?.id === f.id ? "bg-[#151622]" : ""
                      }`}
                    >
                      <td className="py-2.5 pr-2 font-mono text-[#F5EBDD] whitespace-nowrap">
                        {f.acq_date} {f.acq_time}
                      </td>
                      <td className="py-2.5 pr-2 text-[#F5EBDD]">{f.region_name || "Offshore/Border"}</td>
                      <td className="py-2.5 pr-2 font-mono text-[#C9B8E8]">
                        {f.instrument}/{f.satellite}
                      </td>
                      <td className="py-2.5 pr-2 font-mono text-[#F5EBDD]">{f.confidence_numeric}%</td>
                      <td className="py-2.5 pr-2 text-right font-mono tabular-nums text-[#D9A45B]">
                        {f.frp.toFixed(1)}
                      </td>
                      <td className="py-2.5 pr-2">
                        {f.is_confirmed_incident ? (
                          <span className="px-2 py-0.5 rounded-md text-[10px] bg-[#D97985]/20 text-[#F5EBDD] border border-[#D97985]/50 whitespace-nowrap">
                            Confirmed Fire
                          </span>
                        ) : f.observation_type === "filtered_non_wildfire_thermal" ? (
                          <span className="px-2 py-0.5 rounded-md text-[10px] bg-[#151622] text-[#AFA9C4] border border-[#2E3042] whitespace-nowrap">
                            {f.thermal_filter_flag}
                          </span>
                        ) : (
                          <span className="px-2 py-0.5 rounded-md text-[10px] bg-[#D9A45B]/15 text-[#D9A45B] border border-[#D9A45B]/35 whitespace-nowrap">
                            Thermal Candidate
                          </span>
                        )}
                      </td>
                      <td className="py-2.5 text-right">
                        <Eye className="w-3.5 h-3.5 inline text-[#AFA9C4] hover:text-[#C9B8E8]" />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
            <h3 className="text-sm font-semibold text-[#F5EBDD] mb-3 flex items-center gap-2">
              <Filter className="w-4 h-4 text-[#C9B8E8]" />
              Observation Inspector
            </h3>
            {selectedFire ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[#F5EBDD]">{selectedFire.region_name || "Tunisia"}</span>
                  <DataOriginBadge origin={selectedFire.data_origin} />
                </div>
                <div className="grid grid-cols-2 gap-2.5 p-3 rounded-xl bg-[#151622] border border-[#2E3042] font-mono text-[11px]">
                  <div>
                    <span className="text-[#AFA9C4] block text-[10px]">Coordinates</span>
                    <span className="text-[#F5EBDD]">{selectedFire.latitude.toFixed(4)}, {selectedFire.longitude.toFixed(4)}</span>
                  </div>
                  <div>
                    <span className="text-[#AFA9C4] block text-[10px]">Brightness / T31</span>
                    <span className="text-[#F5EBDD]">{selectedFire.brightness} K / {selectedFire.bright_t31 ?? "—"} K</span>
                  </div>
                  <div>
                    <span className="text-[#AFA9C4] block text-[10px]">FRP</span>
                    <span className="text-[#D9A45B]">{selectedFire.frp} MW</span>
                  </div>
                  <div>
                    <span className="text-[#AFA9C4] block text-[10px]">Day/Night</span>
                    <span className="text-[#F5EBDD]">{selectedFire.daynight === "D" ? "Daytime Pass" : "Nighttime Pass"}</span>
                  </div>
                </div>
                <p className="text-[11px] text-[#AFA9C4] leading-relaxed">{selectedFire.classification_note}</p>
                <button
                  onClick={() => handleConfirmToggle(selectedFire)}
                  className={`w-full py-2.5 rounded-lg text-xs font-semibold flex items-center justify-center gap-1.5 border transition-colors ${
                    selectedFire.is_confirmed_incident
                      ? "bg-[#151622] text-[#F5EBDD] border-[#2E3042] hover:bg-[#272836]"
                      : "bg-[#D9A45B]/15 text-[#D9A45B] border-[#D9A45B]/45 hover:bg-[#D9A45B]/25"
                  }`}
                >
                  <CheckCircle className="w-3.5 h-3.5" />
                  {selectedFire.is_confirmed_incident
                    ? "Revert to Unconfirmed Anomaly"
                    : "Verify as Confirmed Wildfire Incident"}
                </button>
              </div>
            ) : (
              <p className="text-xs text-[#AFA9C4]">Select an observation row to inspect satellite telemetry.</p>
            )}
          </div>

          <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] p-5">
            <h3 className="text-sm font-semibold text-[#F5EBDD] mb-3 flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-[#F2C6D2]" />
              Active Spatial Clusters
            </h3>
            <div className="space-y-2 max-h-52 overflow-y-auto">
              {clusters.slice(0, 6).map((c, idx) => (
                <div
                  key={idx}
                  className="p-2.5 rounded-xl bg-[#151622] border border-[#2E3042] flex items-center justify-between text-xs"
                >
                  <div>
                    <p className="font-medium text-[#F5EBDD]">{c.region_name}</p>
                    <p className="text-[10px] font-mono text-[#AFA9C4]">
                      {c.cluster_lat.toFixed(2)}°N, {c.cluster_lon.toFixed(2)}°E
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="font-mono font-semibold text-[#D9A45B]">{c.count} det.</span>
                    <p className="text-[10px] text-[#AFA9C4]">Max {c.max_frp} MW</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
