import React, { useEffect, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  Bell,
  BrainCircuit,
  Compass,
  Cpu,
  Database,
  FileText,
  Flame,
  Info,
  LogIn,
  LogOut,
  Map,
  Menu,
  Shield,
  X,
} from "lucide-react";
import { pyrionApi, setStoredToken } from "./api/client";
import { AuthModal, OnboardingModal } from "./components/Modals";
import { PyrionLogo } from "./components/PyrionLogo";
import { SelectField } from "./components/SelectField";
import { ToastContainer, type ToastMessage } from "./components/Feedback";
import { AlertManagement } from "./modules/AlertManagement";
import { CommandCenter } from "./modules/CommandCenter";
import { DataManagement } from "./modules/DataManagement";
import { EnvironmentalIntelligence } from "./modules/EnvironmentalIntelligence";
import { GeospatialRiskMap } from "./modules/GeospatialRiskMap";
import { HistoricalAnalytics } from "./modules/HistoricalAnalytics";
import { LiveFireMonitoring } from "./modules/LiveFireMonitoring";
import { ModelIntelligence } from "./modules/ModelIntelligence";
import { PredictiveRiskAnalysis } from "./modules/PredictiveRiskAnalysis";
import { ReportGeneration } from "./modules/ReportGeneration";
import type { ModuleId, RegionItem, UserProfile } from "./types/pyrion";

interface NavItem {
  id: ModuleId;
  label: string;
  subtitle: string;
  icon: React.FC<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { id: "command-center", label: "Command Center", subtitle: "Operational Overview", icon: Compass },
  { id: "geospatial-map", label: "Geospatial Risk Map", subtitle: "Tunisia MapLibre View", icon: Map },
  { id: "live-fires", label: "Live Fire Monitoring", subtitle: "NASA FIRMS Anomalies", icon: Flame },
  { id: "predictive-risk", label: "Predictive Risk", subtitle: "NWP Forecast + SHAP", icon: BrainCircuit },
  { id: "historical-analytics", label: "Historical Analytics", subtitle: "Seasons & Hotspots", icon: BarChart3 },
  { id: "environmental-intel", label: "Environmental Intel", subtitle: "ERA5 Weather & NDVI", icon: Activity },
  { id: "alerts", label: "Alert Management", subtitle: "Thresholds & Triage", icon: Bell },
  { id: "model-intel", label: "Model Intelligence", subtitle: "Calibration & Metrics", icon: Cpu },
  { id: "data-management", label: "Data Management", subtitle: "APIs, Uploads & QA", icon: Database },
  { id: "reports", label: "Report Generation", subtitle: "PDF & CSV Exports", icon: FileText },
];

export function App() {
  const [activeModule, setActiveModule] = useState<ModuleId>("command-center");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [regions, setRegions] = useState<RegionItem[]>([]);
  const [selectedRegionId, setSelectedRegionId] = useState<number | undefined>(undefined);
  const [horizonHours, setHorizonHours] = useState<24 | 48 | 72>(24);
  const [user, setUser] = useState<UserProfile | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [onboardingOpen, setOnboardingOpen] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const notify = (type: "success" | "error" | "info", title: string, detail?: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, type, title, detail }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5000);
  };

  useEffect(() => {
    pyrionApi
      .getRegions()
      .then(setRegions)
      .catch((err) => notify("error", "Failed to load region directory", err.message));
    const hasToken = (() => {
      try {
        return Boolean(sessionStorage.getItem("pyrion_token"));
      } catch {
        return false;
      }
    })();
    if (hasToken) {
      pyrionApi
        .getMe()
        .then(setUser)
        .catch(() => {
          setStoredToken(null);
        });
    }
  }, []);

  const handleNavigate = (mod: ModuleId, regionId?: number) => {
    if (regionId !== undefined) setSelectedRegionId(regionId);
    setActiveModule(mod);
    setSidebarOpen(false);
  };

  const handleSignOut = () => {
    setStoredToken(null);
    setUser(null);
    notify("info", "Signed Out", "Switched to read-only observer session.");
  };

  const currentNav = NAV_ITEMS.find((n) => n.id === activeModule) || NAV_ITEMS[0];

  return (
    <div className="min-h-screen bg-[#151622] text-[#F5EBDD] flex">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/65 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Left Sidebar Navigation */}
      <aside
        className={`fixed lg:sticky lg:top-0 lg:h-screen inset-y-0 left-0 z-40 w-64 shrink-0 bg-[#1B1C29] border-r border-[#2E3042] flex flex-col transition-transform duration-200 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="h-16 px-4 border-b border-[#2E3042] flex items-center justify-between">
          <PyrionLogo />
          <button
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden text-[#AFA9C4] hover:text-[#F5EBDD]"
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1" aria-label="PYRION Modules">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeModule === item.id;
            return (
              <button
                key={item.id}
                onClick={() => handleNavigate(item.id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-left transition-colors border ${
                  active
                    ? "bg-[#C9B8E8]/15 text-[#F5EBDD] border-[#C9B8E8]/45"
                    : "text-[#AFA9C4] hover:bg-[#20212D] hover:text-[#F5EBDD] border-transparent"
                }`}
              >
                <Icon className={`w-4 h-4 shrink-0 ${active ? "text-[#C9B8E8]" : "text-[#AFA9C4]"}`} />
                <div className="min-w-0">
                  <p className="text-xs font-semibold truncate">{item.label}</p>
                  <p className="text-[10px] text-[#AFA9C4]/80 truncate">{item.subtitle}</p>
                </div>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#2E3042] space-y-2">
          <button
            onClick={() => setOnboardingOpen(true)}
            className="w-full flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs text-[#C9B8E8] bg-[#C9B8E8]/10 hover:bg-[#C9B8E8]/20 border border-[#C9B8E8]/30 transition-colors"
          >
            <Info className="w-3.5 h-3.5" />
            Scientific Protocol
          </button>

          {user ? (
            <div className="p-2.5 rounded-xl bg-[#20212D] border border-[#2E3042] flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="text-xs font-semibold text-[#F5EBDD] truncate">{user.full_name}</p>
                <p className="text-[10px] font-mono text-[#F2C6D2] uppercase">{user.role}</p>
              </div>
              <button
                onClick={handleSignOut}
                title="Sign Out"
                className="p-1.5 rounded-lg hover:bg-[#151622] text-[#AFA9C4] hover:text-[#F5EBDD]"
              >
                <LogOut className="w-3.5 h-3.5" />
              </button>
            </div>
          ) : (
            <button
              onClick={() => setAuthModalOpen(true)}
              className="w-full flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium bg-[#20212D] hover:bg-[#272836] text-[#F5EBDD] border border-[#2E3042] transition-colors"
            >
              <LogIn className="w-3.5 h-3.5 text-[#F2C6D2]" />
              Operator Sign In
            </button>
          )}
        </div>
      </aside>

      {/* Main Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-4 lg:px-6 bg-[#1B1C29]/90 backdrop-blur border-b border-[#2E3042] flex items-center justify-between gap-3 sticky top-0 z-20">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-1.5 rounded-lg bg-[#20212D] border border-[#2E3042] text-[#F5EBDD]"
              aria-label="Open navigation"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div className="min-w-0">
              <h1 className="text-sm sm:text-base font-bold text-[#F5EBDD] truncate tracking-tight">{currentNav.label}</h1>
              <p className="text-[11px] text-[#AFA9C4] truncate hidden sm:block">{currentNav.subtitle}</p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <SelectField
              aria-label="Global Region Filter"
              wrapperClassName="hidden sm:inline-flex"
              value={selectedRegionId ?? ""}
              onChange={(e) => setSelectedRegionId(e.target.value ? Number(e.target.value) : undefined)}
            >
              <option value="">Tunisia (All 24 Gov.)</option>
              {regions.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name} ({r.code})
                </option>
              ))}
            </SelectField>

            <div className="hidden md:inline-flex items-center gap-1.5 h-9 px-3 rounded-lg bg-[#20212D] border border-[#2E3042] text-[11px] font-mono text-[#C9B8E8]">
              <Shield className="w-3.5 h-3.5 text-[#F2C6D2]" />
              {user ? user.role.toUpperCase() : "READ-ONLY"}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-y-auto">
          <AnimatePresence mode="wait">
            <motion.div
              key={activeModule}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -4 }}
              transition={{ duration: 0.16 }}
            >
              {activeModule === "command-center" && (
                <CommandCenter
                  selectedRegionId={selectedRegionId}
                  horizonHours={horizonHours}
                  onNavigate={handleNavigate}
                  onNotify={notify}
                />
              )}
              {activeModule === "geospatial-map" && (
                <GeospatialRiskMap
                  regions={regions}
                  horizonHours={horizonHours}
                  onHorizonChange={setHorizonHours}
                  onNavigate={handleNavigate}
                  user={user}
                  onRequireAuth={() => setAuthModalOpen(true)}
                  onNotify={notify}
                />
              )}
              {activeModule === "live-fires" && (
                <LiveFireMonitoring
                  regions={regions}
                  selectedRegionId={selectedRegionId}
                  user={user}
                  onRequireAuth={() => setAuthModalOpen(true)}
                  onNotify={notify}
                />
              )}
              {activeModule === "predictive-risk" && (
                <PredictiveRiskAnalysis
                  regions={regions}
                  selectedRegionId={selectedRegionId}
                  horizonHours={horizonHours}
                  onHorizonChange={setHorizonHours}
                  onNotify={notify}
                />
              )}
              {activeModule === "historical-analytics" && (
                <HistoricalAnalytics
                  regions={regions}
                  selectedRegionId={selectedRegionId}
                  onNotify={notify}
                />
              )}
              {activeModule === "environmental-intel" && (
                <EnvironmentalIntelligence
                  regions={regions}
                  selectedRegionId={selectedRegionId}
                  onNotify={notify}
                />
              )}
              {activeModule === "alerts" && (
                <AlertManagement
                  user={user}
                  onRequireAuth={() => setAuthModalOpen(true)}
                  onNotify={notify}
                />
              )}
              {activeModule === "model-intel" && (
                <ModelIntelligence
                  horizonHours={horizonHours}
                  onHorizonChange={setHorizonHours}
                  user={user}
                  onRequireAuth={() => setAuthModalOpen(true)}
                  onNotify={notify}
                />
              )}
              {activeModule === "data-management" && (
                <DataManagement
                  user={user}
                  onRequireAuth={() => setAuthModalOpen(true)}
                  onNotify={notify}
                />
              )}
              {activeModule === "reports" && (
                <ReportGeneration
                  regions={regions}
                  selectedRegionId={selectedRegionId}
                  horizonHours={horizonHours}
                  onNotify={notify}
                />
              )}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>

      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onSuccess={(u) => {
          setUser(u);
          notify("success", "Authenticated", `Signed in as ${u.full_name} (${u.role})`);
        }}
        onError={(msg) => notify("error", "Sign In Failed", msg)}
      />
      <OnboardingModal open={onboardingOpen} onClose={() => setOnboardingOpen(false)} />
      <ToastContainer toasts={toasts} onDismiss={(id) => setToasts((p) => p.filter((x) => x.id !== id))} />
    </div>
  );
}

export default App;
