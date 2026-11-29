import sys
from pathlib import Path
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from casgs_rv.dashboard.components import dashboard_footer, load_styles
from casgs_rv.dashboard.navigation import render_sidebar
from casgs_rv.dashboard.services.state_manager import init_session_state
from casgs_rv.dashboard.views import (
    render_decision_centre_page,
    render_home_page,
    render_jury_demo_page,
    render_lab3d_page,
    render_model_validation_page,
    render_benchmark_page,
    render_safety_lab_page,
    render_workflow_page,
)


st.set_page_config(
    page_title="CASGS-RV | 3D EV Charging & AI Control Laboratory",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()
page = render_sidebar()
load_styles()

if page == "Home & Getting Started":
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

dashboard_footer()
