import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import App from "../App";
import { DataOriginBadge, RiskBadge } from "../components/Badges";

// Mock maplibre-gl so JSDOM without WebGL renders cleanly
vi.mock("maplibre-gl", () => ({
  default: {
    Map: class {
      addControl() {}
      on() {}
      remove() {}
      isStyleLoaded() {
        return false;
      }
    },
    NavigationControl: class {},
    ScaleControl: class {},
    Popup: class {
      setLngLat() { return this; }
      setHTML() { return this; }
      addTo() { return this; }
    },
  },
}));

describe("PYRION UI Components & Navigation", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/regions/geojson")) {
          return new Response(JSON.stringify({ type: "FeatureCollection", features: [] }), { status: 200 });
        }
        if (url.includes("/regions")) {
          return new Response(
            JSON.stringify([
              {
                id: 1,
                code: "TN-32",
                name: "Jendouba",
                country_code: "TUN",
                region_type: "governorate",
                bioclimatic_zone: "Humid Kroumirie Forest",
                centroid_lat: 36.63,
                centroid_lon: 8.75,
                area_km2: 3102,
                forest_cover_pct: 38.6,
                mean_elevation_m: 445,
                mean_slope_deg: 15.6,
                dominant_land_cover: "Dense Cork & Zeen Oak Forest",
              },
            ]),
            { status: 200 }
          );
        }
        if (url.includes("/dashboard/overview")) {
          return new Response(
            JSON.stringify({
              generated_at: "2026-12-16T21:00:00Z",
              data_mode: "simulated_demonstration",
              data_origins: ["simulated_demonstration"],
              kpis: {
                active_thermal_anomalies_14d: 12,
                confirmed_wildfire_incidents: 0,
                total_historical_observations: 145,
                filtered_non_wildfire_anomalies: 3,
                high_risk_regions_count: 2,
                active_alerts_count: 1,
                monitored_regions_count: 24,
              },
              high_risk_zones: [],
              all_region_risks: [
                {
                  region_id: 1,
                  code: "TN-32",
                  name: "Jendouba",
                  probability: 0.68,
                  risk_category: "High",
                  predicted_at: "2026-12-16T21:00:00Z",
                  data_freshness_hours: 1.5,
                  data_origin: "simulated_demonstration",
                },
              ],
              environmental_conditions: {
                mean_temperature_c: 22.4,
                mean_relative_humidity_pct: 54.0,
                mean_wind_speed_ms: 4.5,
                mean_soil_moisture: 0.19,
                mean_ndvi: 0.41,
                latest_observed_at: "2026-12-16T12:00:00Z",
              },
              monthly_activity: [{ month: "2026-08", observations: 24 }],
              models_status: [
                {
                  id: 1,
                  model_name: "XGBoost Gradient Boosted Trees (24h)",
                  algorithm: "xgboost",
                  version: "v1.0.0",
                  horizon_hours: 24,
                  roc_auc: 0.86,
                  pr_auc: 0.62,
                  trained_at: "2026-12-16T20:00:00Z",
                },
              ],
              data_sources_summary: [],
              last_ingestion: null,
              thresholds: { low: 0.15, moderate: 0.35, high: 0.6, extreme: 0.8 },
            }),
            { status: 200 }
          );
        }
        if (url.includes("/reports")) {
          return new Response(JSON.stringify([]), { status: 200 });
        }
        if (url.includes("/auth/me")) {
          return new Response(JSON.stringify({ detail: "Not authenticated" }), { status: 401 });
        }
        return new Response(JSON.stringify([]), { status: 200 });
      })
    );
  });

  it("renders PYRION Command Center and distinguishes simulated demo data", async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Tunisia Operational Theater/i)).toBeInTheDocument();
    });
    expect(screen.getAllByText(/Simulated Demo Data/i).length).toBeGreaterThan(0);
    expect(screen.getByText("Jendouba")).toBeInTheDocument();
  });

  it("navigates across modules and opens Report Generation form", async () => {
    render(<App />);
    await waitFor(() => expect(screen.getAllByText("Command Center").length).toBeGreaterThan(0));

    fireEvent.click(screen.getByText("Report Generation"));
    await waitFor(() => {
      expect(screen.getByText(/Generate Wildfire Intelligence Report/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByText("Predictive Risk"));
    await waitFor(() => {
      expect(screen.getByText(/Validated Horizon/i)).toBeInTheDocument();
      expect(screen.getByText(/Live NWP Forecast/i)).toBeInTheDocument();
    });
  });

  it("renders risk and data origin badges accurately", () => {
    render(
      <div>
        <RiskBadge category="Extreme" />
        <DataOriginBadge origin="real_observation" />
        <DataOriginBadge origin="simulated_demonstration" />
      </div>
    );
    expect(screen.getByText("Extreme")).toBeInTheDocument();
    expect(screen.getByText("Real Observation")).toBeInTheDocument();
    expect(screen.getByText("Simulated Demo Data")).toBeInTheDocument();
  });
});
