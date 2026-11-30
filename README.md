# CASGS-RV — Certainty-Aware Replay-Verified Safe Gain Tuning

**AI-Driven Closed-Loop Control Optimization for EV Charger DC-Link Voltage Regulation**  
**Target:** TECHgium 10th Edition | **Stage:** Offline Software-in-the-Loop (SIL) Proof of Concept

---

## 1. Project Overview
CASGS-RV is a safety-verified supervisory AI gain-tuning architecture for a 30 kW, 800 V EV fast-charger DC-link system. Rather than allowing a machine learning model to directly command power-electronic currents or blindly deploy unverified PI gains, CASGS-RV pairs a fast deterministic PI inner loop with a Gaussian Process (GP) surrogate optimizer gated by a three-stage verification pipeline, Recursive Least Squares (RLS) capacitance identification, rate-limited bumpless deployment, and runtime safety protection.

## 2. Problem Statement
Fixed PI controller gains tuned for nominal operating points can exhibit sluggish settling or excessive voltage overshoot when EV charger operating conditions shift (e.g., ±30% DC-link capacitance aging, load steps up to 30 kW, or grid voltage sags). Conversely, directly deploying AI-recommended gains without verification risks instability, soft-constraint violations, or protective hardware trips.

## 3. Proposed Solution & Core Innovation
CASGS-RV separates **fast deterministic control (`0.1 ms`)** from **slow supervisory AI optimization**, enforcing three sequential safety gates before any gain update is permitted:
- **Gate 1 — Empirical Safe Region Verification:** Verifies candidate `(Kp, Ki)` against empirically validated safe/unsafe gain datasets and bounded projection.
- **Gate 2 — Certainty Assessment:** Evaluates multi-factor heuristic certainty (GP epistemic uncertainty, safe-region margin, sensor health, and domain membership) against a `0.70` threshold.
- **Gate 3 — Robust Digital Twin Replay:** Parameterizes a digital twin with RLS-estimated & independently validated capacitance `C_hat`, verifies twin tracking trust (`RMSE <= 2.0 V`), and simulates 9 robustness cases (`±15%` capacitance × 3 noise seeds) before issuing `APPROVE` or `HOLD`.

## 4. System Specifications (`config.py`)
| Parameter | Value | Description |
|---|---|---|
| Rated Power (`P_RATED`) | `30 kW` | EV charger rated power |
| Reference Voltage (`V_REF`) | `800 V` | Nominal DC-link setpoint |
| Nominal Capacitance (`C_NOMINAL`) | `2.0 mF` | DC-link capacitor bank (±30% variation) |
| Current-Loop Time Constant (`TAU`) | `1.0 ms` | Inner current loop dynamics |
| Current Limit (`I_MAX`) | `±45 A` | Converter current saturation ceiling |
| Soft Voltage Limits (`V_MIN`, `V_MAX`) | `760–840 V` | ±5% regulation band |
| Hard Trip Limits (`V_TRIP_MIN`, `V_TRIP_MAX`) | `720–880 V` | ±10% protective shutdown limits |
| Simulation Step (`DT`) | `0.1 ms` | Euler integration step (`10 kHz`) |

## 5. System Architecture
```text
Plant Event ─▶ Noise-Robust RLS ─▶ Independent Validation ─▶ GP Candidate Selection
                                                                      │
Runtime Safety Monitor ◀─ Bumpless Deployment ◀─ Gate 3 (Twin) ◀─ Gate 2 (Certainty) ◀─ Gate 1 (Safe Region)
```
See [`docs/SYSTEM_ARCHITECTURE.md`](docs/SYSTEM_ARCHITECTURE.md) and [`docs/ALGORITHM_REFERENCE.md`](docs/ALGORITHM_REFERENCE.md) for full details.

## 6. Technology Stack
- **Language:** Python 3.14.3
- **Scientific & ML:** `numpy`, `scipy`, `pandas`, `scikit-learn` (Gaussian Process Regressor), `joblib`, `control`
- **Dashboard & Visualization:** `streamlit==1.67.0`, `plotly==7.2.0`, Graphviz, custom CSS Grid light industrial theme

## 7. Project Directory Structure
```text
CASGS-RV/
├── app.py                      # Streamlit dashboard entry point
├── pyproject.toml              # PEP 621 package configuration (src/ layout)
├── requirements.txt            # Pinned application dependencies
├── requirements-lock.txt       # Full tested environment lockfile
├── src/casgs_rv/               # Core Python package
│   ├── core/                   # Authoritative system config & thresholds
│   ├── plant/                  # EV charger DC-link plant & disturbances
│   ├── control/                # Deterministic & baseline PI controllers
│   ├── ai/                     # GP surrogate model & candidate selection
│   ├── verification/           # Safe region & Gate 1–3 verification
│   ├── estimation/             # RLS capacitance ID, IV, sensor health & events
│   ├── deployment/             # Rate-limited bumpless gain deployment
│   ├── safety/                 # Runtime safety monitoring & protection
│   ├── simulation/             # Closed-loop & protected simulation engines
│   ├── evaluation/             # Cost function, metrics & performance eval
│   ├── pipeline/               # Autonomous approval & E2E orchestration
│   └── dashboard/              # Streamlit views, components, charts & utils
├── experiments/                # Benchmark, ablation & report generators
├── tests/                      # Unit & legacy module test scripts
├── validation/                 # Step 15 regression, safety & dashboard suites
├── final_validation/           # Generated validation reports, manifests & metrics
├── scripts/                    # Windows launchers, freeze & validation runners
├── models/                     # Trained GP models & PSO baseline gains
├── results/refined/            # Recorded benchmark, ablation & report datasets
├── assets/styles.css           # Light industrial CSS design system
├── .streamlit/config.toml      # Default light theme configuration
├── .github/workflows/          # GitHub Actions CI validation workflow
├── docs/                       # Architecture, algorithm, user & roadmap docs
└── demo/                       # Jury demonstration scripts, scenarios & Q&A
```

## 8. Installation & Execution Instructions (Windows)

### Quick Setup & Launch
1. Run `scripts\setup_environment.bat` to create `.venv` and install pinned dependencies.
2. Run `scripts\launch_dashboard.bat` (or `.venv\Scripts\python.exe -m streamlit run app.py`) to start the dashboard at `http://localhost:8501`.

### Manual Setup
```cmd
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run app.py

cd CASGS-RV
.venv\Scripts\python.exe -m streamlit run app.py
```

### Running Simulations & Validation
- **Quick Validation:** `scripts\run_validation.bat --quick` (or `python scripts\run_final_validation.py --quick`)
- **Full Validation:** `scripts\run_validation.bat --full` (or `python scripts\run_final_validation.py --full`)

### Running with Docker (Cross-Platform)
```bash
# Build and launch the dashboard at http://localhost:8501
docker compose up --build

# Or run the validation suite inside the container
docker compose --profile validate run --rm casgs-rv-validate
```

## 9. Experimental Validation Summary (Verified)
- **Comparative Benchmark (`216` runs):** 6 controllers × 36 scenarios (`12` scenarios × `3` seeds). CASGS-RV achieved a **91.67% safe-run rate (33/36)**, **9.62% paired IAE improvement** over Verified Startup PI across completed pairs (`32.1%` in deployed runs), **76.58% fewer constraint violations**, and **50.60% lower worst voltage deviation** than Unfiltered GP.
- **Autonomous Approval:** `3` genuine approval scenarios out of `12` evaluated (`9` successful subsequent offline deployments; `9` HOLD decisions preserving safe startup gains).
- **Gate Ablation (`48` candidates):** Full CASGS-RV had `0` unsafe acceptances (`0` total accepted due to Gate 2 conservatism). Gate 3 uniquely blocked **Candidate #33**, which passed Gates 1 & 2 but caused a trip and 8 violations in independent validation.

## 10. Interactive 3D Frontend & User Modes (Step 15B)
- **8-Page Laboratory Navigation:**
  1. `Home & Getting Started` — Beginner onboarding & plain-language glossary
  2. `Interactive 3D Control Laboratory` — Three.js WebGL EV charger & synchronized playback
  3. `Step-by-Step AI Workflow` — 12-stage 3D supervisory architecture walkthrough
  4. `AI Decision Centre` — Plain-language explanations, certainty gauges & 3D Safe Gain Region
  5. `Safety & Fault Laboratory` — Fault injection (`ai_failure`, `sensor_failure`, `sensor_nan`, `sensor_bias`) & protection
  6. `Performance Benchmark` — 6-controller 216-run comparison & exports
  7. `Model Validation` — 48-candidate Gate Ablation & technical report
  8. `Guided Jury Demonstration` — 7 curated presentation demos (`"AI proposes. Evidence verifies. Control executes."`)
- **Experience Modes:** Switch between **Beginner Mode** (plain language & simplified controls) and **Engineering Mode** (all 13 scenario inputs, GP uncertainty, residuals & audit tables) without resetting simulations.
- **Themes & Offline 3D:** Default **Light** theme + optional **Dark** engineering theme; Three.js r128 + `OrbitControls` bundled locally in `src/casgs_rv/dashboard/assets/js/` with automatic 2D Canvas fallback if WebGL is unavailable.

## 11. Known Limitations & Project Status
- **Offline SIL POC Only:** Evaluated in Python numerical simulation; not validated on physical converters or HIL testbenches.
- **Real-Time Ineligibility:** Python 9-case replay requires ~140–180 ms, exceeding the strict `5 ms` freshness window (`0` strict real-time eligible deployments).
- **Combined Disturbance Limitation:** Extreme simultaneous load step + grid voltage sag + low capacitance trips all 6 evaluated controllers.
- **Empirical vs. Formal:** Empirical safe regions and Gate 2 heuristics are not formal Lyapunov stability proofs.

See [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) and [`docs/INDUSTRIAL_INTEGRATION_ROADMAP.md`](docs/INDUSTRIAL_INTEGRATION_ROADMAP.md) for full details.
