"""Page 3: Step-by-Step AI Workflow (Tasks 18–21)."""
import streamlit as st
from casgs_rv.dashboard.components import page_header, section_heading
from casgs_rv.dashboard.services.playback_adapter import build_playback_frames
from casgs_rv.dashboard.services.workflow_adapter import build_workflow_stages
from casgs_rv.dashboard.scene3d.scene_component import render_3d_laboratory


def render_workflow_page():
    theme = st.session_state.get("ui_theme", "Light")
    mode = st.session_state.get("user_mode", "Beginner")

    page_header(
        eyebrow="STEP-BY-STEP SUPERVISORY WORKFLOW",
        title="12-Stage CASGS-RV Verification & Control Pipeline",
        description=(
            "Walk through how CASGS-RV separates fast deterministic PI control from slower supervisory AI verification. "
            "Downstream gates remain 'NOT EVALUATED' if an upstream check blocks progression."
        ),
    )

    adapted = st.session_state.get("adapted_result")
    if adapted is None:
        st.info("👈 Run a simulation in **⚡ 3D Control Laboratory** first to populate the 12-stage workflow with actual backend telemetry.")
        return

    cands = adapted.get("candidate_audit", [])
    if len(cands) > 1:
        cand_idx = st.selectbox(
            "Select Evaluated GP Candidate",
            list(range(len(cands))),
            index=min(st.session_state.get("selected_candidate_idx", 0), len(cands) - 1),
            format_func=lambda i: f"Rank #{cands[i].get('rank', i+1)} — Kp={cands[i].get('proposed_kp', 0):.4f}, Ki={cands[i].get('proposed_ki', 0):.1f} ({cands[i].get('decision', 'N/A')})",
            key="wf_cand_select",
        )
        st.session_state.selected_candidate_idx = cand_idx
    else:
        cand_idx = 0

    stages = build_workflow_stages(adapted, candidate_idx=cand_idx)
    cur_step = int(st.session_state.get("workflow_step", 1))
    cur_step = max(1, min(12, cur_step))

    # Workflow Navigation Controls (Task 20)
    n1, n2, n3, n4, n5, n6 = st.columns([1, 1, 1, 1, 2, 1.5])
    if n1.button("⏮ Start", use_container_width=True, key="wf_start"):
        cur_step = 1
    if n2.button("◀ Prev", use_container_width=True, key="wf_prev"):
        cur_step = max(1, cur_step - 1)
    if n3.button("Next ▶", use_container_width=True, type="primary", key="wf_next"):
        cur_step = min(12, cur_step + 1)
    if n4.button("⏭ Results", use_container_width=True, key="wf_end"):
        cur_step = 12
    with n5:
        cur_step = st.selectbox(
            "Jump to Step",
            list(range(1, 13)),
            index=cur_step - 1,
            format_func=lambda s: f"Step {s} of 12: {stages[s-1]['title']}",
            label_visibility="collapsed",
            key="wf_jump_select",
        )
    with n6:
        auto_cam = st.checkbox("Auto-Focus 3D", value=st.session_state.get("workflow_auto_camera", True), key="wf_autocam")
        st.session_state.workflow_auto_camera = auto_cam

    st.session_state.workflow_step = cur_step
    st.progress(cur_step / 12.0, text=f"Workflow Progress: Step {cur_step} of 12 — {stages[cur_step-1]['title']}")

    active_stage = stages[cur_step - 1]
    slug = active_stage["status_slug"]
    badge_html = f'<span class="telemetry-status-pill pill-{slug}"><span class="pill-dot"></span><span>{active_stage["status"]}</span></span>'

    # Active Stage Card
    st.markdown(f"""
    <div class="casgs-card" style="border-left: 4px solid var(--casgs-primary);">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
            <div class="casgs-card-title" style="margin:0;">{active_stage['icon']} Step {active_stage['step']} / 12: {active_stage['title']}</div>
            {badge_html}
        </div>
        <div class="casgs-card-body" style="margin-top:8px;">
            {active_stage['plain_text']}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Metrics for active stage
    m_cols = st.columns(min(4, max(1, len(active_stage["metrics"]))))
    for i, (k, v) in enumerate(active_stage["metrics"].items()):
        m_cols[i % len(m_cols)].metric(k, str(v))

    # 3D Supervisory Architecture View
    playback = build_playback_frames(adapted, max_frames=200)
    render_3d_laboratory(
        {
            "scenario": adapted["scenario"],
            "approval": adapted["approval"],
            "specs": adapted["specs"],
            "gain_updates": adapted["gain_updates"],
            "playback": playback,
            "stages": stages,
        },
        mode="workflow",
        theme=theme,
        height=500,
        active_step=cur_step,
        auto_camera=auto_cam,
    )

    with st.expander("📋 All 12 Stages Overview", expanded=(mode == "Engineering")):
        for s in stages:
            st.markdown(f"**Step {s['step']}. {s['title']}** — `{s['status']}`: {s['plain_text']}")
