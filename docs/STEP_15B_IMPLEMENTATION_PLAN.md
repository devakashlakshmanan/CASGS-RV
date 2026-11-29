# Step 15B — Interactive 3D Frontend Implementation Plan

## 1. Existing Frontend Audit & Limitations
- **Current Structure:** `app.py` routes to 6 pages under `src/casgs_rv/dashboard/views/` (`overview.py`, `simulation.py`, `verification.py`, `benchmark.py`, `ablation.py`, `report.py`), using `components.py`, `charts.py`, `navigation.py`, and `utils.py`.
- **Identified Limitations:**
  1. **Beginner Accessibility:** Assumes familiarity with `Kp`, `Ki`, `IAE`, `RLS`, `GP uncertainty`, and `HOLD` without progressive disclosure or plain-language onboarding.
  2. **Visualization:** Uses only static Graphviz diagrams and 2D Plotly charts; lacks an interactive 3D physical EV charging system, 3D supervisory workflow, synchronized timeline playback, and 3D safe gain-region surface.
  3. **Input Pre-Visualization:** Adjusting scenario inputs does not preview the proposed load/grid disturbance profile or out-of-domain status before running the simulation.
  4. **Experiment Comparison & Jury Mode:** No persistent previous-experiment comparison, no dedicated Safety & Fault Laboratory, and no distraction-free Guided Jury Demonstration mode.

## 2. Proposed 8-Page Architecture
1. **Home & Getting Started:** Interactive beginner onboarding, plain-language glossary, system overview, and quick-start cards.
2. **Interactive 3D Control Laboratory:** Simplified & Advanced operating-condition inputs, pre-simulation disturbance preview, Three.js WebGL 3D EV charging system with animated power/control flows, component inspector, and synchronized playback waveforms.
3. **Step-by-Step AI Workflow:** Interactive 12-stage 3D supervisory architecture with step-by-step navigation (`Step X of 12`), play/pause, auto-camera focus, and actual backend gate/stage telemetry.
4. **AI Decision Centre:** Plain-language deterministic explanation engine, candidate audit table with status filters, 4 certainty gauges, and **Interactive 3D Safe Gain Region** (Kp × Ki × Cost/Uncertainty).
5. **Safety & Fault Laboratory:** Backend-supported fault scenarios (AI failure, sensor failure/NaN, sensor bias/noise, unsafe candidate rejection, insufficient certainty, combined disturbances), 3D fault highlighting, and safety architecture breakdown.
6. **Performance Benchmark:** 6-controller 216-run comparison, interactive metric/scenario filters, paired comparisons, and CSV/JSON exports.
7. **Model Validation:** Gate ablation study (`48` candidates, Candidate #33 case study), RLS/IV validation, and technical report downloads.
8. **Guided Jury Demonstration:** Distraction-free presentation mode with 7 curated demos (`"AI proposes. Evidence verifies. Control executes."`), large KPIs, 3D scene, and narration cards.

## 3. Experience Modes & Themes
- **Modes:** Persistent **Beginner Mode** (plain language, simplified sliders, key indicators) and **Engineering Mode** (all 13 scenario parameters, GP uncertainty, residuals, full audit tables). Switching modes preserves session state without rerunning simulations.
- **Themes:** Default **Light Industrial Theme** (`#F1F5F9` / `#FFFFFF` / `#0D9488`) + optional **Dark Engineering Laboratory Theme** (`#0B1120` / `#111C2E` / `#14B8A6`) applied consistently across CSS, Plotly charts, and Three.js 3D scenes.

## 4. Backend-to-Frontend Data Adapters (`src/casgs_rv/dashboard/services/`)
- `simulation_adapter.py`: Normalizes `run_dashboard_simulation()` outputs (`scenario`, `approval`, `candidate_audit`, `replay_cases`, `baseline`, `adaptive`, `deployment_log`, `runtime_log`, metrics) into JSON-safe Python dicts (converting NumPy arrays, handling `NaN`/`Inf` as `None`, separating simulation time from computation time).
- `workflow_adapter.py`: Maps actual backend approval/simulation records into the 12 sequential workflow stages (marking downstream gates `Not Evaluated` if upstream fails).
- `playback_adapter.py`: Prepares downsampled (peak/event-preserving) waveform frames for smooth browser-side playback without rerunning Python.

## 5. 3D Visualization & Offline Dependencies
- **Three.js r128 + OrbitControls** bundled locally in `src/casgs_rv/dashboard/assets/js/` (`three.min.js`, `OrbitControls.js`) — zero external internet dependency.
- Integrated via a bidirectional-capable HTML/JS Streamlit component (`st.components.v1.html` + `st.components.v1.declare_component` or query/state bridge) with **graceful 2D Canvas/SVG fallback** if WebGL is unavailable.

## 6. Testing & Acceptance Criteria
- Backend checksums & regression suite (`29/29` backend, `13/13` safety, `8/8` experimental) remain unchanged and passing.
- Adapter unit tests verify backend-to-frontend consistency (HOLD never shows deployment; unevaluated gates never show pass; early trip stops playback).
- `AppTest` functional tests verify all 8 pages, Beginner/Engineering modes, Light/Dark themes, and presets.
