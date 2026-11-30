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
    render_landing_page,
    render_home_page,
    render_lab3d_page,
    render_workflow_page,
    render_decision_centre_page,
    render_safety_lab_page,
    render_benchmark_page,
    render_model_validation_page,
    render_jury_demo_page,
)


# ==========================================
# PAGE CONFIGURATION & INITIALIZATION
# ==========================================

if "active_page" not in st.session_state:
    st.session_state.active_page = "Overview & Landing"

is_landing_init = st.session_state.active_page == "Overview & Landing"

st.set_page_config(
    page_title="CASGS RV | Certainty Aware Safe Gain Tuning",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed" if is_landing_init else "expanded",
)

# Render compact branded navigation sidebar (hidden when on Landing Page)
page = render_sidebar()

# Track page transitions for 3D perspective entrance animation
if st.session_state.get("_prev_page") != page:
    st.session_state._prev_page = page
    st.session_state._transition_key = st.session_state.get("_transition_key", 0) + 1

load_styles(
    is_landing=(page == "Overview & Landing"),
    transition_key=st.session_state.get("_transition_key", 1),
)


# ==========================================
# PAGE ROUTER
# ==========================================

if page == "Overview & Landing":
    render_landing_page()
elif page == "Home & Getting Started":
    render_home_page()
elif page == "Interactive 3D Control Laboratory":
    render_lab3d_page()
elif page == "Step-by-Step AI Workflow":
    render_workflow_page()
elif page == "AI Decision Centre":
    render_decision_centre_page()
elif page == "Safety & Fault Laboratory":
    render_safety_lab_page()
elif page == "Performance Benchmark":
    render_benchmark_page()
elif page == "Model Validation":
    render_model_validation_page()
elif page == "Guided Jury Demonstration":
    render_jury_demo_page()


# ==========================================
# APPLICATION FOOTER
# ==========================================

if page != "Overview & Landing":
    dashboard_footer()
