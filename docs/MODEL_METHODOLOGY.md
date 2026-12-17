# PYRION — Machine Learning Methodology & Risk Thresholds

## 1. 10-Stage Leak-Free Data Engineering Pipeline (`ml/pipeline.py`)

1. **Data Acquisition:** Loads aligned meteorological, fire observation, and region geometry tables.
2. **Validation:** Enforces physical bounds (temperature `[-10, 56] °C`, RH `[1, 100]%`, wind `[0, 60] m/s`, Tunisia coordinate envelope, `FRP >= 0`).
3. **Duplicate Removal:** Deduplicates weather by `(region_id, date)` and satellite passes within `0.01°` and `15 min`.
4. **Coordinate Normalization:** Standardizes WGS84 (`EPSG:4326`) coordinates and assigns missing `region_id` via Shapely containment / nearest centroid.
5. **Spatiotemporal Alignment & Strictly Causal Lags:** Joins meteorological state at `t₀` with target window `(t₀, t₀ + H]`. Lag counts (`prev_fires_7d`, `prev_fires_30d`) count anomalies strictly `< t₀` (preventing same-day future leakage), and prior fire frequency is counted strictly before the weather window start.
6. **Filtered Label Construction:** Excludes `filtered_non_wildfire_thermal` anomalies (industrial flares, low-confidence noise); assigns binary label `1` if `>=1` valid candidate occurs within `(t₀, t₀ + H]`. Negative samples (`y = 0`) are sampled exclusively from region-days with active meteorological & satellite coverage.
7. **Embargoed 3-Way Chronological Split:** Splits sequentially into `Train -> Embargo (ceil(H/24) days) -> Calibration -> Embargo (ceil(H/24) days) -> Holdout Test`. The embargo gap eliminates multi-day target-window overlap leakage for 48h and 72h horizons.
8. **Train-Only Imputation:** Within-region and global median imputation parameters are fit strictly on `Train`, then applied to `Calibration` and `Test` splits.
9. **Within-Train Spatial Generalization Check:** Evaluates 4-fold `GroupKFold` grouped by `bioclimatic_zone` strictly inside `Train` so `Test` remains an untouched final holdout.
10. **Quality Audit Report:** Persists counts of rejected rows, filtered anomalies, duplicates, embargo days, split cutoffs, and class balance.

---

## 2. Historical Reanalysis vs. Live Future Forecasts (Critical Separation)

- **Copernicus ERA5 (`cds.climate.copernicus.eu`):** Provides **historical atmospheric reanalysis** (~5-day lag). ERA5 is **never** presented or substituted as a live future weather forecast.
- **Open-Meteo NWP (`api.open-meteo.com/v1/forecast`):** Provides genuine hourly multi-model NWP forecasts (ECMWF/ICON/GFS) for `24h`, `48h`, and `72h` horizons. If live forecasting is disabled (`PYRION_ENABLE_LIVE_FORECAST=false`) or unreachable, future predictions return `503 Service Unavailable` and are disabled in the UI rather than substituting stale historical weather.
- **Scenario Replay Mode:** Analysts can explicitly run `mode="scenario_replay"` to test sensitivity over historical baseline conditions; outputs are permanently tagged `scenario_replay_historical_baseline` (`Scenario Replay (Non-Forecast)`).

---

## 3. Models, Platt Calibration & Evaluation (`ml/train.py`)

PYRION trains three models independently for each validated forecast horizon (`24h`, `48h`, `72h`):
- **Logistic Regression Baseline:** `StandardScaler` + `LogisticRegression(class_weight="balanced")` + post-hoc Platt Sigmoid calibration
- **Random Forest Classifier:** `RandomForestClassifier(class_weight="balanced_subsample", max_depth=10)` + post-hoc Platt Sigmoid calibration
- **XGBoost Classifier:** `XGBClassifier` with `scale_pos_weight = neg_count / pos_count` + post-hoc Platt Sigmoid calibration

Because class weighting (`balanced` / `scale_pos_weight`) inflates raw predicted probabilities, post-hoc Platt scaling (`LogisticRegression` on base model log-odds fit on the embargoed calibration split) restores calibrated occurrence probabilities.

### Evaluation Metrics Tracked
- Precision, Recall, F1-Score
- ROC-AUC & Precision-Recall AUC (PR-AUC)
- Brier Score, Brier Skill Score (vs. training base rate), and Expected Calibration Error (ECE)
- 5-bin Quantile Calibration Reliability Curve
- Holdout Confusion Matrix & Within-Train Spatial Group CV ROC-AUC

---

## 4. Configurable Risk Categories

Default calibrated probability thresholds (configurable via `.env`):
| Category | Default Probability Range | Operational Interpretation |
|---|---|---|
| **Very Low** | `< 0.15` | Low meteorological & fuel susceptibility |
| **Low** | `0.15 – 0.349` | Seasonal baseline monitoring |
| **Moderate** | `0.35 – 0.599` | Elevated dryness/wind; watch status |
| **High** | `0.60 – 0.799` | Significant occurrence probability; alert threshold |
| **Extreme** | `>= 0.80` | Severe compound heat, wind & fuel dryness |

> **Scientific Disclaimer:** These thresholds are configurable decision-support tiers—they are **not** official civil-defense fire danger standards (such as Canadian FWI or EFFIS classes). SHAP attributions explain the base model's log-odds prior to monotonic Platt scaling and do **not** prove physical causation.
