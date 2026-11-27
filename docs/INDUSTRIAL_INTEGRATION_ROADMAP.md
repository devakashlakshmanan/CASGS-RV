# CASGS-RV Industrial Integration and Deployment Roadmap

**Project:** CASGS-RV — Certainty-Aware Replay-Verified Safe Gain Tuning  
**Current Stage:** Offline Software-in-the-Loop (SIL) Proof of Concept (Python Simulation)  
**Target Domain:** EV Fast Charger DC-Link Voltage Regulation (30 kW, 800 V DC-Link)

> **Important Scope Notice:** CASGS-RV is currently an offline Python simulation-based proof of concept (`DT = 0.1 ms`). No Hardware-in-the-Loop (HIL) or physical power electronics validation has been performed. All embedded, DSP, and hardware integration components described below are **proposed future architecture**, not implemented features.

---

## 1. Current Architecture (Implemented SIL POC)

CASGS-RV enforces a strict separation between fast deterministic closed-loop control and slow supervisory AI gain optimization:

1. **Fast Deterministic Loop (`DT = 0.1 ms`, 10 kHz):**
   - `PIController` executes deterministic discrete-time voltage regulation with current saturation (`±45 A`) and anti-windup.
   - `RuntimeSafetyMonitor` continuously checks hard trip limits (`720–880 V`), soft violation persistence (`760–840 V`, `5 ms`), oscillation (`20 Vpp`, 4 crossings in `50 ms`), and sensor health.
   - AI **never** directly actuates converter current references; it only proposes `(Kp, Ki)` updates to the deterministic PI controller.
2. **Slow Supervisory Layer (Asynchronous / Offline):**
   - `noise_robust_rls` + `independent_validation` estimate and verify DC-link capacitance `C_hat`.
   - `GPCostModel` + `recommend_candidates` shortlist candidate `(Kp, Ki)` pairs.
   - Sequential 3-Gate Verification (`SafeGainGate` → `CertaintyGate` → `ReplayVerificationGate`) authorizes or holds candidate gains.
   - `GainDeploymentManager` performs rate-limited (`KP_RATE_LIMIT = 5.0 /s`, `KI_RATE_LIMIT = 2000.0 /s`), bumpless (`< 1e-8 A` jump) gain transitions along verified safe paths.

### Why AI Must Not Replace the Fast Control Loop
- **Determinism & Worst-Case Execution Time (WCET):** Embedded current/voltage inner loops require bounded microsecond execution; GP inference and digital-twin replay have variable, millisecond-scale latency.
- **Safety Certification:** Deterministic PI control with hardware/firmware protection is auditable and certifiable under industrial standards, whereas black-box ML policies cannot be formally certified for inner-loop power electronics actuation.

---

## 2. Proposed Industrial Architecture (Future Target)

| Layer | Proposed Component | Role in Commercial EV Charger | Status |
|---|---|---|---|
| **Power Stage** | 30 kW Bidirectional AC-DC / DC-DC Converter | Physical 800 V DC-link capacitor bank (`2 mF`), IGBT/SiC switching stage | Proposed |
| **Sensing** | Isolated Hall-Effect Current & Differential Voltage Sensors | High-bandwidth `V_dc`, `I_load`, grid voltage sampling with hardware anti-aliasing | Proposed |
| **Real-Time DSP / MCU** | Deterministic Control Firmware (e.g., TI C2000 / STM32G4) | 10–20 kHz PI loop, anti-windup, bumpless gain register update, hardware trip comparator | Proposed |
| **Supervisory Processor** | Embedded Linux SoC / Industrial Edge Compute | Runs RLS estimation, GP inference, Gate 1–3 verification, diagnostic logging | Proposed |
| **Digital Twin Engine** | Compiled C/C++ or RT-Optimized Twin Kernel | Executes 9-case replay verification within strict freshness budgets | Proposed |
| **Comms & OCPP/CAN** | Isolated CAN-FD / SPI / Industrial Ethernet + Charger CMS | Asynchronous telemetry transfer & fleet diagnostics | Proposed |

---

## 3. Phased Industrial Development Roadmap

### Phase 1 — Software-in-the-Loop (SIL) *(Current Stage — Complete)*
- High-fidelity Python plant & disturbance simulation (`DT = 0.1 ms`).
- Integrated regression testing (29/29 backend tests, 13/13 negative cases), comparative benchmarking (216 runs), gate ablation (48 candidates), and reproducible packaging.

### Phase 2 — Real-Time Feasibility & Optimization
- Profile replay verification latency (currently ~140–180 ms in Python vs `5 ms` freshness window).
- Port digital-twin replay kernel to compiled C/C++ / Cython with parallelized 9-case execution.
- Implement explicit deployment-time freshness revalidation and asynchronous supervisory scheduling.

### Phase 3 — Hardware-in-the-Loop (HIL)
- Deploy deterministic PI + bumpless deployment + runtime monitor firmware onto an actual target DSP/MCU.
- Interface with a real-time power-electronics simulator (e.g., OPAL-RT, Typhoon HIL, or dSPACE) to validate timing, quantization, ADC noise, and communication latency.

### Phase 4 — Low-Power Physical Prototype
- Controlled laboratory validation on an isolated low-voltage DC-DC/AC-DC benchtop prototype under qualified supervision.
- Verify RLS capacitance estimation against physical capacitor tolerances, ESR effects, and switching ripple.

### Phase 5 — EV Charger Integration
- Integrate supervisory processor with commercial 30 kW charger control architecture, hardware overvoltage/overcurrent crowbar/trip circuits, and CAN/OCPP telemetry.

### Phase 6 — Production Validation & Certification
- Long-duration thermal/aging reliability testing, FMEA, IEC 61851 / UL 2202 safety compliance, cybersecurity hardening, and maintainability audits.
