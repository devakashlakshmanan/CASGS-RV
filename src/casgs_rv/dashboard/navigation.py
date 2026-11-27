import streamlit as st
from casgs_rv.dashboard.components import brand

PAGES = {
    "Project Overview": {
        "title": "System Overview",
        "icon": "🏢"
    },
    "Interactive Simulation": {
        "title": "Plant Simulation",
        "icon": "⚡"
    },
    "AI & Gate Verification": {
        "title": "Verification Intelligence",
        "icon": "🛡️"
    },
    "Controller Benchmark": {
        "title": "Performance Analytics",
        "icon": "📊"
    },
    "Gate Ablation Study": {
        "title": "Gate Ablation",
        "icon": "🔬"
    },
    "Final Performance Report": {
        "title": "Technical Report",
        "icon": "📋"
    }
}


def render_sidebar():
    with st.sidebar:
        brand()

        st.markdown('<div class="sidebar-nav-label">Platform Navigation</div>', unsafe_allow_html=True)

        selected_key = st.radio(
            "Dashboard Navigation",
            list(PAGES.keys()),
            format_func=lambda k: f"{PAGES[k]['icon']}  {PAGES[k]['title']}",
            label_visibility="collapsed",
            key="platform_nav_radio"
        )

        st.markdown("""
        <div class="sidebar-spec-panel">
            <div class="sidebar-spec-title">
                <span>System Specs</span>
                <span style="font-size: 9px; opacity: 0.65;">30 kW</span>
            </div>
            <div class="sidebar-spec-row"><span>Rated Power</span><b>30 kW</b></div>
            <div class="sidebar-spec-row"><span>Reference V<sub>dc</sub></span><b>800 V</b></div>
            <div class="sidebar-spec-row"><span>Nominal C<sub>0</sub></span><b>2.0 mF</b></div>
            <div class="sidebar-spec-row"><span>Current Limit</span><b>±45 A</b></div>
            <div class="sidebar-spec-row"><span>Soft Band (±5%)</span><b>760–840 V</b></div>
            <div class="sidebar-spec-row"><span>Hard Band (±10%)</span><b>720–880 V</b></div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class="sidebar-status-box">
            <div class="status-indicator">
                <span class="status-dot"></span>
                <span>OFFLINE SIMULATION</span>
            </div>
            <div class="status-subtext">Research Prototype • Hardware Disconnected</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class="sidebar-theme-guide">
            <b>Appearance Mode:</b> Toggle Dark/Light theme via <b>Settings (⋮) → Theme</b>.
        </div>
        """, unsafe_allow_html=True)

        return selected_key
