import React, { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { Download, Layers, MapPin, Upload } from "lucide-react";
import { pyrionApi } from "../api/client";
import { DataOriginBadge, RiskBadge } from "../components/Badges";
import { SelectField } from "../components/SelectField";
import type { FireObservation, ModuleId, RegionItem, UserProfile } from "../types/pyrion";

interface Props {
  regions: RegionItem[];
  horizonHours: 24 | 48 | 72;
  onHorizonChange: (h: 24 | 48 | 72) => void;
  onNavigate: (mod: ModuleId, regionId?: number) => void;
  user: UserProfile | null;
  onRequireAuth: () => void;
  onNotify: (type: "success" | "error" | "info", title: string, detail?: string) => void;
}

export const GeospatialRiskMap: React.FC<Props> = ({
  regions,
  horizonHours,
  onHorizonChange,
  onNavigate,
  user,
  onRequireAuth,
  onNotify,
}) => {
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const [mapLoaded, setMapLoaded] = useState(false);

  const [showRiskLayer, setShowRiskLayer] = useState(true);
  const [showForestLayer, setShowForestLayer] = useState(false);
  const [showActiveFires, setShowActiveFires] = useState(true);
  const [showClusters, setShowClusters] = useState(true);
  const [fireDays, setFireDays] = useState(60);

  const [cursorCoord, setCursorCoord] = useState<{ lat: number; lon: number }>({
    lat: 35.65,
    lon: 9.55,
  });
  const [selectedFeature, setSelectedFeature] = useState<Record<string, unknown> | null>(null);
  const [riskGeoJson, setRiskGeoJson] = useState<
    (GeoJSON.FeatureCollection & { forecast_available?: boolean; forecast_error?: string | null }) | null
  >(null);
  const [fires, setFires] = useState<FireObservation[]>([]);

  const riskGeoJsonRef = useRef<GeoJSON.FeatureCollection | null>(null);
  const firesRef = useRef<FireObservation[]>([]);

  useEffect(() => {
    riskGeoJsonRef.current = riskGeoJson;
  }, [riskGeoJson]);

  useEffect(() => {
    firesRef.current = fires;
  }, [fires]);

  const loadMapData = async () => {
    try {
      const [gridRes, firesRes] = await Promise.all([
        pyrionApi.getRiskMapGeoJson(horizonHours),
        pyrionApi.getActiveFires({ days: fireDays, includeFiltered: true }),
      ]);
      setRiskGeoJson(gridRes);
      setFires(firesRes.items);
    } catch (err) {
      onNotify("error", "Map Data Load Failed", err instanceof Error ? err.message : undefined);
    }
  };

  useEffect(() => {
    loadMapData();
  }, [horizonHours, fireDays]);

  useEffect(() => {
    if (!mapContainerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: {
        version: 8,
        sources: {
          "esri-dark-gray": {
            type: "raster",
            tiles: [
              "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
            ],
            tileSize: 256,
            attribution: "Esri, HERE, Garmin, OpenStreetMap contributors",
          },
        },
        layers: [
          {
            id: "background-base",
            type: "background",
            paint: { "background-color": "#151622" },
          },
          {
            id: "esri-dark-gray-layer",
            type: "raster",
            source: "esri-dark-gray",
            minzoom: 0,
            maxzoom: 16,
            paint: { "raster-opacity": 0.85, "raster-brightness-max": 0.82 },
          },
        ],
      },
      center: [9.55, 34.4],
      zoom: 5.8,
      minZoom: 4,
      maxZoom: 14,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(new maplibregl.ScaleControl({ maxWidth: 120, unit: "metric" }), "bottom-left");

    map.on("mousemove", (e) => {
      setCursorCoord({
        lat: Number(e.lngLat.lat.toFixed(4)),
        lon: Number(e.lngLat.lng.toFixed(4)),
      });
    });

    map.on("load", () => {
      map.addSource("tunisia-regions", {
        type: "geojson",
        data: riskGeoJsonRef.current || { type: "FeatureCollection", features: [] },
      });

      map.addLayer({
        id: "regions-risk-fill",
        type: "fill",
        source: "tunisia-regions",
        paint: {
          "fill-color": [
            "case",
            ["!", ["has", "probability"]],
            "#20212D",
            [
              "interpolate",
              ["linear"],
              ["to-number", ["get", "probability"], 0],
              0.0,
              "#3B3D54",
              0.15,
              "#C9B8E8",
              0.4,
              "#D9A45B",
              0.65,
              "#D98A5B",
              0.85,
              "#D97985",
            ],
          ],
          "fill-opacity": 0.45,
        },
      });

      map.addLayer({
        id: "regions-forest-fill",
        type: "fill",
        source: "tunisia-regions",
        layout: { visibility: "none" },
        paint: {
          "fill-color": [
            "interpolate",
            ["linear"],
            ["coalesce", ["get", "forest_cover_pct"], 0],
            0,
            "#20212D",
            10,
            "#4B4469",
            25,
            "#C9B8E8",
            40,
            "#F2C6D2",
          ],
          "fill-opacity": 0.52,
        },
      });

      map.addLayer({
        id: "regions-outline",
        type: "line",
        source: "tunisia-regions",
        paint: {
          "line-color": "#C9B8E8",
          "line-width": 1.1,
          "line-opacity": 0.72,
        },
      });

      map.addSource("fire-observations", {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features: firesRef.current.map((f) => ({
            type: "Feature",
            properties: {
              id: f.id,
              instrument: f.instrument,
              satellite: f.satellite,
              acq_date: f.acq_date,
              acq_time: f.acq_time,
              frp: f.frp,
              confidence_numeric: f.confidence_numeric,
              observation_type: f.observation_type,
              is_confirmed_incident: f.is_confirmed_incident,
              thermal_filter_flag: f.thermal_filter_flag,
              data_origin: f.data_origin,
            },
            geometry: { type: "Point", coordinates: [f.longitude, f.latitude] },
          })),
        },
      });

      map.addLayer({
        id: "fire-heatmap-clusters",
        type: "heatmap",
        source: "fire-observations",
        paint: {
          "heatmap-weight": ["interpolate", ["linear"], ["coalesce", ["get", "frp"], 5], 0, 0.2, 50, 1],
          "heatmap-intensity": 0.85,
          "heatmap-radius": 22,
          "heatmap-opacity": 0.52,
          "heatmap-color": [
            "interpolate",
            ["linear"],
            ["heatmap-density"],
            0,
            "rgba(0,0,0,0)",
            0.25,
            "#C9B8E8",
            0.5,
            "#F2C6D2",
            0.75,
            "#D9A45B",
            1,
            "#D97985",
          ],
        },
      });

      map.addLayer({
        id: "fire-points",
        type: "circle",
        source: "fire-observations",
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["coalesce", ["get", "frp"], 5], 1, 4.5, 50, 9.5],
          "circle-color": [
            "case",
            ["==", ["get", "observation_type"], "filtered_non_wildfire_thermal"],
            "#AFA9C4",
            ["==", ["get", "is_confirmed_incident"], true],
            "#D97985",
            "#D9A45B",
          ],
          "circle-stroke-width": 1.3,
          "circle-stroke-color": "#151622",
          "circle-opacity": 0.92,
        },
      });

      map.on("click", "regions-risk-fill", (e) => {
        const feat = e.features?.[0];
        if (feat?.properties) {
          setSelectedFeature(feat.properties);
        }
      });

      map.on("click", "fire-points", (e) => {
        const feat = e.features?.[0];
        if (feat?.properties && feat.geometry.type === "Point") {
          const p = feat.properties;
          new maplibregl.Popup()
            .setLngLat(feat.geometry.coordinates as [number, number])
            .setHTML(
              `<div style="font-size:11px;line-height:1.5">
                <strong style="color:#D9A45B">${p.instrument}/${p.satellite} Thermal Anomaly</strong><br/>
                Date: ${p.acq_date} ${p.acq_time} UTC<br/>
                FRP: ${p.frp} MW · Conf: ${p.confidence_numeric}%<br/>
                Flag: ${p.thermal_filter_flag}<br/>
                <span style="color:#AFA9C4">${p.data_origin}</span>
              </div>`
            )
            .addTo(map);
        }
      });

      map.on("mouseenter", "regions-risk-fill", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "regions-risk-fill", () => {
        map.getCanvas().style.cursor = "";
      });
      map.resize();
      setMapLoaded(true);
    });

    mapRef.current = map;
    return () => {
      setMapLoaded(false);
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;

    const regSrc = map.getSource("tunisia-regions") as maplibregl.GeoJSONSource | undefined;
    if (regSrc && riskGeoJson) {
      regSrc.setData(riskGeoJson);
    }

    const fireSrc = map.getSource("fire-observations") as maplibregl.GeoJSONSource | undefined;
    if (fireSrc) {
      fireSrc.setData({
        type: "FeatureCollection",
        features: fires.map((f) => ({
          type: "Feature",
          properties: {
            id: f.id,
            instrument: f.instrument,
            satellite: f.satellite,
            acq_date: f.acq_date,
            acq_time: f.acq_time,
            frp: f.frp,
            confidence_numeric: f.confidence_numeric,
            observation_type: f.observation_type,
            is_confirmed_incident: f.is_confirmed_incident,
            thermal_filter_flag: f.thermal_filter_flag,
            data_origin: f.data_origin,
          },
          geometry: { type: "Point", coordinates: [f.longitude, f.latitude] },
        })),
      });
    }
  }, [mapLoaded, riskGeoJson, fires]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    if (map.getLayer("regions-risk-fill")) {
      map.setLayoutProperty("regions-risk-fill", "visibility", showRiskLayer ? "visible" : "none");
    }
    if (map.getLayer("regions-forest-fill")) {
      map.setLayoutProperty("regions-forest-fill", "visibility", showForestLayer ? "visible" : "none");
    }
    if (map.getLayer("fire-points")) {
      map.setLayoutProperty("fire-points", "visibility", showActiveFires ? "visible" : "none");
    }
    if (map.getLayer("fire-heatmap-clusters")) {
      map.setLayoutProperty("fire-heatmap-clusters", "visibility", showClusters ? "visible" : "none");
    }
  }, [mapLoaded, showRiskLayer, showForestLayer, showActiveFires, showClusters]);

  const handleExportGeoJson = () => {
    if (!riskGeoJson) return;
    const blob = new Blob([JSON.stringify(riskGeoJson, null, 2)], { type: "application/geo+json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `pyrion_tunisia_risk_${horizonHours}h.geojson`;
    a.click();
    URL.revokeObjectURL(url);
    onNotify("success", "GeoJSON Exported", `Downloaded Tunisia ${horizonHours}h risk layer.`);
  };

  const handleImportGeoJson = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!user || user.role === "viewer") {
      onRequireAuth();
      e.target.value = "";
      return;
    }
    try {
      const parsed = JSON.parse(await file.text());
      const res = await pyrionApi.importGeoJson(parsed);
      onNotify("success", "GeoJSON Imported", `Created ${res.created}, updated ${res.updated} regions.`);
      loadMapData();
    } catch (err) {
      onNotify("error", "GeoJSON Import Failed", err instanceof Error ? err.message : undefined);
    } finally {
      e.target.value = "";
    }
  };

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-[#20212D] border border-[#2E3042] px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex rounded-lg bg-[#151622] border border-[#2E3042] p-0.5">
            {([24, 48, 72] as const).map((h) => (
              <button
                key={h}
                onClick={() => onHorizonChange(h)}
                className={`px-3 py-1 rounded-md text-xs font-mono transition-colors ${
                  horizonHours === h ? "bg-[#C9B8E8] text-[#151622] font-semibold" : "text-[#AFA9C4] hover:text-[#F5EBDD]"
                }`}
              >
                {h}h Risk
              </button>
            ))}
          </div>

          <SelectField value={fireDays} onChange={(e) => setFireDays(Number(e.target.value))}>
            <option value={14}>Fires: 14d</option>
            <option value={60}>Fires: 60d</option>
            <option value={180}>Fires: 180d</option>
            <option value={365}>Fires: 365d</option>
          </SelectField>

          <span className="text-[11px] font-mono text-[#C9B8E8] bg-[#151622] px-3 py-1.5 rounded-lg border border-[#2E3042]">
            {cursorCoord.lat.toFixed(4)}°N, {cursorCoord.lon.toFixed(4)}°E
          </span>
        </div>

        <div className="flex items-center gap-2">
          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs bg-[#151622] hover:bg-[#272836] text-[#F5EBDD] border border-[#2E3042] cursor-pointer">
            <Upload className="w-3.5 h-3.5 text-[#C9B8E8]" />
            Import GeoJSON
            <input type="file" accept=".geojson,.json" onChange={handleImportGeoJson} className="hidden" />
          </label>
          <button
            onClick={handleExportGeoJson}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs bg-[#151622] hover:bg-[#272836] text-[#F2C6D2] border border-[#2E3042]"
          >
            <Download className="w-3.5 h-3.5" />
            Export GeoJSON
          </button>
        </div>
      </div>

      {riskGeoJson && riskGeoJson.forecast_available === false && (
        <div className="rounded-xl bg-[#D97985]/12 border border-[#D97985]/40 px-4 py-2.5 text-xs text-[#F5EBDD]">
          <strong className="text-[#D97985]">Live Forecast Overlay Disabled:</strong> {riskGeoJson.forecast_error}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-9 relative rounded-2xl overflow-hidden border border-[#2E3042] bg-[#151622] h-[560px]">
          <div ref={mapContainerRef} className="w-full h-full" />

          <div className="absolute top-3 left-3 z-10 w-56 rounded-xl bg-[#20212D]/95 backdrop-blur border border-[#2E3042] p-3.5 space-y-2 text-xs">
            <div className="flex items-center gap-1.5 font-semibold text-[#F5EBDD] border-b border-[#2E3042] pb-1.5">
              <Layers className="w-3.5 h-3.5 text-[#C9B8E8]" />
              Geospatial Layers
            </div>
            <label className="flex items-center gap-2 cursor-pointer text-[#F5EBDD]">
              <input type="checkbox" checked={showRiskLayer} onChange={(e) => setShowRiskLayer(e.target.checked)} className="accent-[#C9B8E8]" />
              Predicted Risk ({horizonHours}h)
            </label>
            <label className="flex items-center gap-2 cursor-pointer text-[#F5EBDD]">
              <input type="checkbox" checked={showForestLayer} onChange={(e) => setShowForestLayer(e.target.checked)} className="accent-[#F2C6D2]" />
              Forest Cover Density (%)
            </label>
            <label className="flex items-center gap-2 cursor-pointer text-[#F5EBDD]">
              <input type="checkbox" checked={showActiveFires} onChange={(e) => setShowActiveFires(e.target.checked)} className="accent-[#D9A45B]" />
              FIRMS Thermal Markers
            </label>
            <label className="flex items-center gap-2 cursor-pointer text-[#F5EBDD]">
              <input type="checkbox" checked={showClusters} onChange={(e) => setShowClusters(e.target.checked)} className="accent-[#D97985]" />
              Historical Cluster Density
            </label>
          </div>

          <div className="absolute bottom-8 right-3 z-10 rounded-xl bg-[#20212D]/95 border border-[#2E3042] p-3 text-[10px] space-y-1.5">
            <p className="font-semibold text-[#F5EBDD] uppercase tracking-wider">Risk &amp; Marker Legend</p>
            <div className="flex items-center gap-1.5 text-[#AFA9C4]">
              <span className="w-3 h-2 rounded-sm bg-[#C9B8E8]" /> Low
              <span className="w-3 h-2 rounded-sm bg-[#D9A45B] ml-1" /> Mod
              <span className="w-3 h-2 rounded-sm bg-[#D98A5B] ml-1" /> High
              <span className="w-3 h-2 rounded-sm bg-[#D97985] ml-1" /> Ext
            </div>
            <div className="flex items-center gap-3 pt-1 border-t border-[#2E3042] text-[#F5EBDD]">
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-[#D9A45B]" /> Thermal Anomaly
              </span>
              <span className="flex items-center gap-1">
                <span className="w-2 h-2 rounded-full bg-[#AFA9C4]" /> Filtered Flare
              </span>
            </div>
          </div>
        </div>

        <div className="lg:col-span-3 rounded-2xl bg-[#20212D] border border-[#2E3042] p-5 flex flex-col justify-between">
          {selectedFeature ? (
            <div className="space-y-3.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="text-[10px] font-mono text-[#C9B8E8]">{String(selectedFeature.code)}</span>
                  <h3 className="text-base font-bold text-[#F5EBDD]">{String(selectedFeature.name)}</h3>
                  <p className="text-[11px] text-[#AFA9C4]">{String(selectedFeature.bioclimatic_zone)}</p>
                </div>
                <RiskBadge category={String(selectedFeature.risk_category || "Low")} />
              </div>

              <div className="p-3.5 rounded-xl bg-[#151622] border border-[#2E3042] space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="text-[#AFA9C4]">Risk Probability ({horizonHours}h)</span>
                  <span className="font-mono font-semibold text-[#D9A45B]">
                    {selectedFeature.probability !== null && selectedFeature.probability !== undefined
                      ? `${(Number(selectedFeature.probability) * 100).toFixed(1)}%`
                      : "Unavailable"}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[#AFA9C4]">Forest Cover</span>
                  <span className="font-mono text-[#F2C6D2]">{String(selectedFeature.forest_cover_pct)}%</span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-[#AFA9C4]">Mean Elevation</span>
                  <span className="font-mono text-[#F5EBDD] whitespace-nowrap">{String(selectedFeature.mean_elevation_m)} m</span>
                </div>
              </div>

              <DataOriginBadge origin={String(selectedFeature.data_origin || "none")} />

              <button
                onClick={() => onNavigate("predictive-risk", Number(selectedFeature.region_id))}
                className="w-full py-2.5 rounded-lg text-xs font-semibold bg-[#C9B8E8] hover:bg-[#F2C6D2] text-[#151622] transition-colors"
              >
                Inspect SHAP &amp; Forecast →
              </button>
            </div>
          ) : (
            <div className="text-center py-8 space-y-2">
              <MapPin className="w-7 h-7 text-[#C9B8E8] mx-auto" />
              <p className="text-xs font-semibold text-[#F5EBDD]">Click any Tunisian Governorate</p>
              <p className="text-[11px] text-[#AFA9C4] leading-relaxed">
                Inspect calibrated NWP risk probability, forest cover, elevation, and FIRMS thermal anomaly markers.
              </p>
            </div>
          )}

          <div className="pt-4 border-t border-[#2E3042] text-[11px] text-[#AFA9C4] space-y-1">
            <p className="font-semibold text-[#F5EBDD]">Active Region Directory ({regions.length})</p>
            <p>Architecture supports international GeoJSON expansion beyond Tunisia (TUN).</p>
          </div>
        </div>
      </div>
    </div>
  );
};
