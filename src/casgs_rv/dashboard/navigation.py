import streamlit as st
from casgs_rv.dashboard.components import brand

LAB_PAGES = {
    "Home & Getting Started": {"title": "Home & Getting Started", "icon": "🏠"},
    "Interactive 3D Control Laboratory": {"title": "3D Control Laboratory", "icon": "⚡"},
    "Step-by-Step AI Workflow": {"title": "Step-by-Step Workflow", "icon": "🔄"},
    "AI Decision Centre": {"title": "AI Decision Centre", "icon": "🧠"},
    "Safety & Fault Laboratory": {"title": "Safety & Fault Lab", "icon": "🛡️"},
    "Performance Benchmark": {"title": "Performance Benchmark", "icon": "📊"},
    "Model Validation": {"title": "Model Validation", "icon": "🔬"},
    "Guided Jury Demonstration": {"title": "Guided Jury Demo", "icon": "🎯"},
}

PAGES = {
    "Overview & Landing": {"title": "Overview & Landing", "icon": "◈"},
    **LAB_PAGES,
}


def render_sidebar():
    cur_page = st.session_state.get("active_page", "Overview & Landing")
    if cur_page == "Overview & Landing":
        return "Overview & Landing"

    with st.sidebar:
        brand()

        if st.button("← Back to Landing", use_container_width=True, key="sidebar_back_landing"):
            st.session_state.active_page = "Overview & Landing"
            st.rerun()

        # Persistent Experience Mode & Theme Controls (Tasks 5 & 8)
        c_mode, c_theme = st.columns(2)
        with c_mode:
            mode = st.selectbox(
                "Mode",
                ["Beginner", "Engineering"],
                index=0 if st.session_state.get("user_mode", "Beginner") == "Beginner" else 1,
                key="user_mode_select",
                help="Beginner Mode uses plain language; Engineering Mode exposes full parameters and audit tables.",
            )
            st.session_state.user_mode = mode
        with c_theme:
            theme = st.selectbox(
                "Theme",
                ["Light", "Dark"],
                index=0 if st.session_state.get("ui_theme", "Light") == "Light" else 1,
                key="ui_theme_select",
                help="Warm Alabaster Light theme or Carbon Dark Engineering Laboratory.",
            )
            st.session_state.ui_theme = theme

        st.markdown('<div class="sidebar-nav-label">Laboratory Navigation</div>', unsafe_allow_html=True)

        page_keys = list(LAB_PAGES.keys())
        if cur_page not in page_keys:
            cur_page = page_keys[0]

        selected_key = st.radio(
            "Dashboard Navigation",
            page_keys,
            index=page_keys.index(cur_page),
            format_func=lambda k: f"{LAB_PAGES[k]['icon']}  {LAB_PAGES[k]['title']}",
            label_visibility="collapsed",
            key="platform_nav_radio",
        )
        st.session_state.active_page = selected_key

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
                <span>OFFLINE SIL PROTOTYPE</span>
            </div>
            <div class="status-subtext">Simulation Mode • Not Hardware Certified</div>
        </div>
        """, unsafe_allow_html=True)

        return selected_key
