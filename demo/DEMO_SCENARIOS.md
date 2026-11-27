# CASGS-RV Jury Demonstration Scenarios

All scenarios below use actual reproducible simulation runs or recorded experimental datasets from `results/refined/`.

## Scenario A — Successful Autonomous Optimization (Live Simulation)
- **Page:** `Plant Simulation` → `Verification Intelligence`
- **Selection:** `Nominal Load Step` | Noise Seed: `2029`
- **Expected Observed Outcome:**
  - **Approval Decision:** `APPROVE` (passes Gate 1, Gate 2, and Gate 3 9/9 replay).
  - **Deployment:** `4` rate-limited bumpless gain updates initiated at `t = 0.10 s`.
  - **Performance:** ~`34.4%` IAE improvement over Verified Startup PI, `Runtime State = NORMAL`, `Tripped = False`.
  - **Disclosure:** `Real-Time Eligibility = INELIGIBLE` because replay compute (~`0.15 s`–`1.5 s` total) exceeds the strict `5 ms` freshness limit (offline simulation approval).

## Scenario B — Conservative Protective HOLD (Live Simulation)
- **Page:** `Plant Simulation` → `Verification Intelligence`
- **Selection:** `Sensor Noise` | Noise Seed: `2029`
- **Expected Observed Outcome:**
  - **Approval Decision:** `HOLD` at `GATE2` (sensor health / certainty below `0.70` threshold).
  - **Deployment:** `0` gain updates; system safely retains `STARTUP_KP` (`1.763`) and `STARTUP_KI` (`114.48`).
  - **Key Point:** Choosing **not** to optimize under degraded sensor certainty is an intentional safety feature, not a failure.

## Scenario C — Replay Verification Protection (Recorded Ablation Evidence)
- **Page:** `Gate Ablation`
- **Artifact:** `Critical Replay Verification Case Study` — **Candidate #33** (`Combined Disturbances`)
- **Recorded Evidence:**
  - **Gate 1 (Safe Region):** PASSED
  - **Gate 2 (Certainty):** PASSED (`overall_certainty = 0.702 > 0.70`)
  - **Gate 3 (Twin Replay):** **REJECTED** (`0 / 9` replay cases passed)
  - **Independent Validation Outcome:** `FAILED` (`1` protective trip, `8` constraint violations)
  - **Disclosure:** Explicitly presented as recorded counterfactual ablation evidence demonstrating Gate 3's unique protective value.

## Scenario D — Runtime Protection & Combined Disturbance Limitation (Live Simulation)
- **Page:** `Plant Simulation`
- **Selection:** `Combined Disturbances` | Noise Seed: `2032`
- **Expected Observed Outcome:**
  - **Approval Decision:** `HOLD` (0 gain updates).
  - **Runtime Behaviour:** Severe simultaneous stress (`3 -> 30 kW`, `0.85 p.u.` sag, `1.40 mF`) causes voltage to breach `720–880 V`, triggering `TRIPPED` and `ai_locked = True`.
  - **Disclosure:** Demonstrates hardware-limit trip protection and honestly discloses that extreme combined disturbances remain an unresolved ride-through limitation across all 6 tested controllers.

## Scenario E — Comparative Benchmark Evidence (Recorded 216-Run Campaign)
- **Page:** `Performance Analytics`
- **Recorded Evidence:**
  - `6` controllers × `36` scenarios (`216` total runs).
  - `91.67%` (`33/36`) safe-run rate across all 6 controllers.
  - `9.62%` paired IAE improvement vs Verified Startup PI (`32.1%` in deployed runs).
  - `76.58%` fewer constraint violations and `50.60%` lower worst voltage deviation vs Unfiltered GP.
