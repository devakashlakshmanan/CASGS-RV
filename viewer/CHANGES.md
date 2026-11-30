# CASGS-RV Inside View 3D Viewer (`viewer/CHANGES.md`)

## Files Created / Updated
- `viewer/src/materials.js` — Shared PBR materials (`#F8FAF8` white coat, `#15803D` / `#22C55E` green accents, `#C77D3A` copper, `#0891B2` AI cyan, brushed metal, smoked glass) + procedural canvas textures for PCB traces, label plates, and ground contact shadow AO.
- `viewer/src/internals.js` — Detailed named internal assemblies (`INT_ACInputTerminal`, `INT_Breaker`, `INT_Contactors`, `INT_EMIFilter`, `INT_ACDC_Module`, `INT_HeatSink` with 14 instanced fins, `INT_Fan_1`/`2` with spinning 5-blade rotors, `INT_DCLink_CapBank` + `INT_DCLink_Cap_1..6`, `INT_Busbars` with current pulses, `INT_DCDC_Module` with helix-wound transformer, `INT_SensorModule` with Hall rings, `INT_Controller_PCB` with instanced SMD chips & traces, `INT_OutputFuse`, `INT_Harness` control wiring, floating Vdc oscilloscope & gate status panels, and heatsink cyan airflow particles).
- `viewer/src/exterior.js` — Hinged `CHG_Door` swinging open, sliding `CHG_SidePanel`, ghostable `CHG_Shell` (`depthWrite: false`, `renderOrder: 2`), `CHG_Cable` with current pulses, `GRID_Transformer` + `GRID_Pole` sag indicator, and extruded fastback `EV_Body` silhouette + `EV_BatteryPack` SoC bar + ground contact shadows.
- `viewer/src/rk4Fallback.js` — RK4 ODE integrator (`C * dV/dt = I_in - P_load / V`) fallback when waveforms are omitted.
- `viewer/src/partRoles.js` — Role, layer (`power`/`cooling`/`control`), explode direction/distance, and descriptions for all modules.
- `viewer/src/main.js` & `viewer/viewer.bundle.js` (`569.4 kb` IIFE) — `window.CASGSScene` (`init`, `setScenario`, `explode`, `focus`), **Look Inside / Back to outside**, **Follow the Energy** guided tour, Explode slider, X-ray toggle, Layer chips, Parts Tree, and live `data.json` playback (`OFFLINE SIMULATION - HARDWARE DISCONNECTED`).
- `viewer/data.json` — Real `simulate()` waveforms and saved `final_approval_summary.csv` decisions for all 12 scenarios.
