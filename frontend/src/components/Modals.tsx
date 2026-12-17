import React, { useState } from "react";
import { KeyRound, ShieldCheck, X } from "lucide-react";
import { pyrionApi } from "../api/client";
import type { UserProfile } from "../types/pyrion";

export const AuthModal: React.FC<{
  open: boolean;
  onClose: () => void;
  onSuccess: (user: UserProfile) => void;
  onError: (msg: string) => void;
}> = ({ open, onClose, onSuccess, onError }) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const user = await pyrionApi.login(email, password);
      onSuccess(user);
      onClose();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#151622]/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-2xl bg-[#20212D] border border-[#2E3042] p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <KeyRound className="w-4 h-4 text-[#C9B8E8]" />
            <h3 className="text-sm font-semibold text-[#F5EBDD]">Operator &amp; Analyst Authentication</h3>
          </div>
          <button onClick={onClose} className="text-[#AFA9C4] hover:text-[#F5EBDD]">
            <X className="w-4 h-4" />
          </button>
        </div>
        <p className="text-xs text-[#AFA9C4] mt-2 leading-relaxed">
          Sign in with your <code className="text-[#C9B8E8]">analyst</code> or{" "}
          <code className="text-[#F2C6D2]">admin</code> account to trigger live data syncs, upload FIRMS/ERA5
          archives, acknowledge alerts, edit rules, or retrain models.
        </p>

        <form onSubmit={handleSubmit} className="mt-4 space-y-3.5">
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="analyst@pyrion.local"
              className="w-full px-3 py-2 rounded-lg bg-[#151622] border border-[#2E3042] text-sm text-[#F5EBDD] focus:outline-none focus:border-[#C9B8E8]"
            />
          </div>
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-[#AFA9C4] mb-1.5">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter operator password"
              className="w-full px-3 py-2 rounded-lg bg-[#151622] border border-[#2E3042] text-sm text-[#F5EBDD] focus:outline-none focus:border-[#C9B8E8]"
            />
          </div>
          <div className="rounded-xl bg-[#151622] border border-[#2E3042] p-3 text-[11px] text-[#AFA9C4] flex items-start gap-2.5">
            <ShieldCheck className="w-4 h-4 text-[#C9B8E8] shrink-0 mt-0.5" />
            <span>
              Local bootstrap credentials are configured via <code className="text-[#F5EBDD]">.env</code> (see{" "}
              <code className="text-[#F5EBDD]">INSTALLATION.md</code>).
            </span>
          </div>
          <div className="flex justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg text-xs text-[#F5EBDD] bg-[#151622] hover:bg-[#272836] border border-[#2E3042]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#C9B8E8] hover:bg-[#F2C6D2] text-[#151622] transition-colors disabled:opacity-50"
            >
              {loading ? "Signing in..." : "Sign In"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export const OnboardingModal: React.FC<{ open: boolean; onClose: () => void }> = ({ open, onClose }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#151622]/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-2xl rounded-2xl bg-[#20212D] border border-[#2E3042] p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-[#2E3042] pb-3.5">
          <div>
            <h2 className="text-base font-bold text-[#F5EBDD]">
              PYRION Operational &amp; Scientific Protocol
            </h2>
            <p className="text-xs text-[#AFA9C4] mt-0.5">
              Geospatial Wildfire Intelligence — Tunisia Early-Warning Architecture
            </p>
          </div>
          <button onClick={onClose} className="text-[#AFA9C4] hover:text-[#F5EBDD]">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 mt-4 text-xs">
          <div className="p-3.5 rounded-xl bg-[#151622] border border-[#2E3042]">
            <p className="font-semibold text-[#D9A45B]">1. Active Fire Detection (NASA FIRMS)</p>
            <p className="text-[#AFA9C4] mt-1.5 leading-relaxed">
              VIIRS/MODIS satellite radiant heat detections filtered for known Tunisian industrial flares and low-confidence noise. Never equated automatically with confirmed wildfires.
            </p>
          </div>
          <div className="p-3.5 rounded-xl bg-[#151622] border border-[#2E3042]">
            <p className="font-semibold text-[#F2C6D2]">2. Historical Wildfire Analysis</p>
            <p className="text-[#AFA9C4] mt-1.5 leading-relaxed">
              Seasonal peaks, governorate hotspots (Kroumirie, Mogods, Dorsal), and empirical meteorological correlations across multi-year archives.
            </p>
          </div>
          <div className="p-3.5 rounded-xl bg-[#151622] border border-[#2E3042]">
            <p className="font-semibold text-[#C9B8E8]">3. Short-Term Forecast Risk (24h / 48h / 72h)</p>
            <p className="text-[#AFA9C4] mt-1.5 leading-relaxed">
              Driven strictly by live Open-Meteo NWP forecasts (never historical ERA5 reanalysis) and Platt-calibrated ML probabilities with SHAP feature attributions.
            </p>
          </div>
          <div className="p-3.5 rounded-xl bg-[#151622] border border-[#2E3042]">
            <p className="font-semibold text-[#F5EBDD]">4. Environmental Reanalysis (ERA5)</p>
            <p className="text-[#AFA9C4] mt-1.5 leading-relaxed">
              Historical ERA5 2m temperature, derived RH, VPD, wind vectors, soil moisture, and NDVI across Tunisia's 24 governorates.
            </p>
          </div>
        </div>

        <div className="mt-4 p-3.5 rounded-xl bg-[#C9B8E8]/10 border border-[#C9B8E8]/30 text-xs text-[#F5EBDD] leading-relaxed">
          <strong className="text-[#C9B8E8]">Data Provenance Guarantee:</strong> Historical ERA5/demonstration data is never substituted as a live future weather forecast. Scenario replays are explicitly marked <code className="font-mono text-[#F2C6D2]">Scenario Replay (Non-Forecast)</code>.
        </div>

        <div className="flex justify-end mt-5">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg text-xs font-semibold bg-[#C9B8E8] hover:bg-[#F2C6D2] text-[#151622] transition-colors"
          >
            Enter Command Center
          </button>
        </div>
      </div>
    </div>
  );
};
