# CASGS-RV 3D Charger Model & Viewer Notes

## Assumptions & Architecture
- **Units & Axes:** Built in metres in Blender 5.2 (`build_charger.py`) and exported with `export_yup=True` (`+Y` up, `+Z` front in glTF), `export_extras=True`, and `export_apply=True`.
- **Explode Metadata:** Every mesh object (`42` parts, `3,392` triangles total, `718,920` bytes GLB) carries `role`, `explode_dir`, and `explode_dist` in its glTF `extras` (`userData` in Three.js) and in `parts_manifest.json`.
- **Standalone & Embedded API:** `viewer/viewer.bundle.js` (`588.1 kb` IIFE built with `esbuild`, zero CDN) exposes `window.CASGSScene` (`init`, `setScenario`, `explode`, `focus`) and runs standalone via `viewer/index.html` + `viewer/data.json` over local HTTP (`python -m http.server` from the repo root so `../charger_system.glb` and `./data.json` resolve cleanly without `file://` CORS blocks).
- **Truthfulness:** `viewer/data.json` uses real `simulate()` waveforms and saved decisions from `results/refined/final_benchmark/final_approval_summary.csv` (only 3 of 12 scenarios `APPROVE`; all others `HOLD`), labeled `OFFLINE SIMULATION - HARDWARE DISCONNECTED`.
- **Browser Screenshots:** Headless browser screenshots at `1440x900` and `390x844` were not captured in this environment because Playwright/Selenium is not installed; 4 Blender viewport renders were generated and inspected in `renders/`.
