# CASGS-RV — One-Page Executive Summary (TECHgium 10th Edition)

**Certainty-Aware Replay-Verified Safe Gain Tuning for EV Charger DC-Link Voltage Control**  
*Stage: Offline Software-in-the-Loop (SIL) Proof of Concept (`30 kW`, `800 V`, `2.0 mF`, `±45 A`)*

---

### 1. Problem Statement
EV fast-charger DC-link regulators face ±30% capacitor aging, abrupt load steps, and grid voltage sags. Fixed PI gains trade off transient speed against overshoot, while deploying unconstrained AI-recommended gains risks instability and protective trips.

### 2. Proposed Solution & Core Innovation
CASGS-RV decouples a **fast deterministic PI inner loop (`0.1 ms`)** from a **supervisory Gaussian Process (GP) gain optimizer** protected by **three sequential verification gates**, **noise-robust RLS capacitance identification**, **independent validation**, **rate-limited bumpless deployment (`< 1e-8 A` jump)**, and **runtime rollback/trip protection**.

### 3. Architecture
`Plant Telemetry` → `Noise-Robust RLS & Independent Validation (C_hat)` → `GP Surrogate Shortlist` → **Gate 1** (`Empirical Safe Region`) → **Gate 2** (`Multi-Factor Certainty >= 0.70`) → **Gate 3** (`9-Case Digital Twin Replay`) → `Bumpless Rate-Limited PI Update` + `Runtime Safety Monitor`.

### 4. Verified Experimental Evidence (216-Run Benchmark & 48-Candidate Ablation)
- **Safety vs. Unfiltered AI:** `76.58%` fewer constraint violation events (`26` vs `111`) and `50.60%` lower worst voltage deviation (`59.10 V` vs `119.63 V`) compared to Unfiltered GP.
- **Transient Performance:** `9.62%` paired IAE improvement over Verified Startup PI across all 33 completed pairs (`32.1%` mean IAE reduction in the 9 deployed runs).
- **Gate 3 Protective Proof:** In offline ablation, **Candidate #33** passed Gates 1 & 2 (`0.702 > 0.70`) but was blocked by Gate 3 (`0/9` replay) and caused `1` trip and `8` violations in independent validation.

### 5. Industrial Relevance & Current Limitations
- **Industrial Relevance:** Preserves deterministic inner-loop certifiability while enabling safe supervisory AI tuning.
- **Current Limitations:** Offline Python SIL only (no HIL/physical hardware); Python replay (~150 ms) exceeds the `5 ms` real-time freshness window (`0` strict real-time eligible runs); extreme combined disturbances trip all 6 tested controllers; Gate 2 is conservative (`0` accepted in ablation pool).

### 6. Future Scope
Phase 2 compiled C/C++ digital twin profiling (`< 5 ms` replay) → Phase 3 HIL testing → Phase 4–6 low-power prototype and EV charger certification.
