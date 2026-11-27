# Changelog — CASGS-RV Proof of Concept

## [v1.0.0] — 2026-11-27 (Step 15 Final POC Release)
### Added
- **Final Validation Suite (`validation/`, `run_final_validation.py`):** 29 backend regression tests, 13 safety & negative-case tests, 6 safety invariants, 13 dashboard `AppTest` checks, and 8 experimental consistency audits.
- **Implementation Freeze (`freeze_implementation.py`):** SHA-256 manifest, environment snapshot, and verified Step 14 backup.
- **Technical Documentation (`docs/`):** System Architecture, Algorithm Reference, User Guide, Validation Guide, Known Limitations, Data Dictionary, Industrial Integration Roadmap, Real-Time Feasibility, and Industrial Risk Register.
- **Jury Demonstration Kit (`demo/`):** 3/5/10-minute demo scripts, 5 reproducible scenarios, contingency plan, one-page summary, verified metrics, and 35 industry Q&A.
- **Windows Launchers:** `setup_environment.bat`, `launch_dashboard.bat`, and `run_validation.bat`.

### Fixed
- Cleaned `requirements.txt`: removed duplicate unpinned `streamlit` entry, pinned `plotly==7.2.0`, and generated `requirements-lock.txt`.

### Preserved (Unchanged Core)
- All plant dynamics, PI controller, GP models (`models/`), 3-gate verification logic, RLS estimation, gain deployment, runtime protection, and historical experimental CSVs (`results/refined/`) remain untouched.
