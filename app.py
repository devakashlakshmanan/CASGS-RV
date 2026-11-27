import sys
from pathlib import Path
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from casgs_rv.dashboard.components import load_styles, dashboard_footer
from casgs_rv.dashboard.navigation import render_sidebar
from casgs_rv.dashboard.views import (
    render_overview_page,
    render_simulation_page,
    render_verification_page,
    render_benchmark_page,
    render_ablation_page,
    render_report_page,
)


# ==========================================
# PAGE CONFIGURATION & INITIALIZATION
# ==========================================

st.set_page_config(
    page_title="CASGS-RV | Industrial Control Platform",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Load centralized industrial stylesheet
load_styles()

# Render compact branded navigation sidebar
page = render_sidebar()


# ==========================================
# PAGE ROUTER
# ==========================================

if page == "Project Overview":
    render_overview_page()
elif page == "Interactive Simulation":
    render_simulation_page()
elif page == "AI & Gate Verification":
    render_verification_page()
elif page == "Controller Benchmark":
    render_benchmark_page()
elif page == "Gate Ablation Study":
    render_ablation_page()
elif page == "Final Performance Report":
    render_report_page()


# ==========================================
# APPLICATION FOOTER
# ==========================================

dashboard_footer()
