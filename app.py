import streamlit as st

from ui.components import load_styles, dashboard_footer
from ui.navigation import render_sidebar
from ui.views import (
    render_overview_page,
    render_simulation_page,
    render_verification_page,
    render_benchmark_page,
    render_ablation_page,
    render_report_page
)


# ==========================================
# PAGE CONFIGURATION & INITIALIZATION
# ==========================================

st.set_page_config(
    page_title="CASGS-RV | Industrial Control Platform",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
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
