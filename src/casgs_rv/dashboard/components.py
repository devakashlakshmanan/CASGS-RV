from pathlib import Path
from html import escape

import numpy as np
import pandas as pd
import streamlit as st


ROOT = Path(__file__).resolve().parents[3]


def safe_text(value):
    return escape(str(value))


def number(value, digits=2):
    try:
        val = float(value)
        if np.isfinite(val):
            return f"{val:.{digits}f}"
    except (TypeError, ValueError):
        pass
    return "N/A"


def load_styles(is_landing: bool = False, transition_key: int = 0):
    css_path = ROOT / "assets" / "styles.css"
    css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    if st.session_state.get("ui_theme", "Light") == "Dark":
        css += """
        :root {
            --casgs-primary: #E06D44;
            --casgs-secondary: #9B9B9B;
            --casgs-bg: #000000;
            --casgs-surface: #181818;
            --casgs-surface-raised: #1F1F1F;
            --casgs-border: #272727;
            --casgs-border-subtle: #313131;
            --casgs-text: #F4F1EA;
            --casgs-muted: #9B9B9B;
        }
        .stApp, [data-testid="stAppViewContainer"] {
            background-color: #000000 !important;
            color: #F4F1EA !important;
        }
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {
            background-color: #181818 !important;
            border-right-color: #272727 !important;
        }
        .casgs-page-header, .casgs-card, .telemetry-card, .gate-card, .replay-cell,
        .lp-schematic-card, .lp-card, .lp-proof-line, .lp-drawer-panel, .lp-top-banner,
        [data-testid="stPlotlyChart"], [data-testid="stForm"], [data-testid="stDataFrame"] {
            background: #181818 !important;
            border-color: #272727 !important;
            color: #F4F1EA !important;
        }
        .sidebar-spec-panel, .sidebar-theme-guide,
        .lp-schematic-row, .lp-icon-box, .lp-nav-pill {
            background: #1F1F1F !important;
            border-color: #313131 !important;
        }
        .lp-nav {
            background: rgba(24, 24, 24, 0.88) !important;
            border-color: #313131 !important;
        }
        .lp-hero-heading {
            background: linear-gradient(90deg, #FFFFFF 0%, #9B9B9B 100%) !important;
            -webkit-background-clip: text !important;
            background-clip: text !important;
            color: transparent !important;
        }
        .lp-section, .lp-schematic-header { border-color: #272727 !important; }
        .sidebar-spec-row { border-bottom-color: #272727 !important; }
        .status-indicator { color: #F4F1EA !important; }
        .stButton > button[kind="secondary"],
        [data-testid="stBaseButton-secondary"] {
            background-color: #1F1F1F !important;
            color: #F4F1EA !important;
            border: 1px solid #313131 !important;
        }
        .stButton > button[kind="secondary"]:hover,
        [data-testid="stBaseButton-secondary"]:hover {
            background-color: #272727 !important;
            border-color: #E06D44 !important;
            color: #E06D44 !important;
        }
        """
    css += """
    [data-testid="stAppDeployButton"],
    .stDeployButton {
        display: none !important;
    }
    """
    if is_landing:
        css += """
        [data-testid="stSidebar"],
        [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"],
        [data-testid="stHeader"],
        [data-testid="stToolbar"] {
            display: none !important;
            width: 0 !important;
            min-width: 0 !important;
            height: 0 !important;
        }
        [data-testid="stMain"] .block-container {
            max-width: 1140px !important;
            margin-left: auto !important;
            margin-right: auto !important;
            padding-top: 1.5rem !important;
        }
        .stApp,
        .stApp * {
            -webkit-user-select: none !important;
            -moz-user-select: none !important;
            user-select: none !important;
        }
        .lp-card, .lp-card *,
        .lp-schematic-card, .lp-schematic-card *,
        .lp-proof-line, .lp-proof-line *,
        .lp-drawer-panel, .lp-drawer-panel *,
        [data-testid="stExpanderDetails"], [data-testid="stExpanderDetails"] *,
        [data-testid="stDataFrame"], [data-testid="stDataFrame"] *,
        input, textarea {
            -webkit-user-select: text !important;
            -moz-user-select: text !important;
            user-select: text !important;
        }
        """
    if transition_key > 0:
        anim_name = f"casgsPageSlide_{transition_key}"
        css += f"""
        @keyframes {anim_name} {{
            0% {{
                opacity: 0;
                transform: translate3d(36px, 0, 0) scale(0.99);
            }}
            100% {{
                opacity: 1;
                transform: translate3d(0, 0, 0) scale(1);
            }}
        }}
        [data-testid="stMain"] .block-container {{
            animation: {anim_name} 480ms cubic-bezier(0.22, 1, 0.36, 1) both;
        }}
        @media (prefers-reduced-motion: reduce) {{
            [data-testid="stMain"] .block-container {{
                animation: none !important;
                transform: none !important;
            }}
        }}
        """
    st.html(f"<style>{css}</style>")


def brand():
    st.html("""
        <div class="casgs-brand">
            <div class="casgs-logo-icon" aria-hidden="true">
                <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" fill="currentColor" viewBox="0 0 256 256">
                    <path d="M215.79,118.17a8,8,0,0,0-5-5.66L153.18,90.9l14.66-73.33a8,8,0,0,0-13.69-7l-112,120a8,8,0,0,0,3,13l57.63,21.61L88.16,238.43a8,8,0,0,0,13.69,7l112-120A8,8,0,0,0,215.79,118.17ZM109.37,214l10.47-52.38a8,8,0,0,0-5-9.06L62,132.71l84.62-90.66L136.16,94.43a8,8,0,0,0,5,9.06l52.8,19.8Z"></path>
                </svg>
            </div>
            <div class="casgs-brand-text">
                <span class="casgs-brand-title">CASGS RV</span>
                <span class="casgs-brand-subtitle">INTELLIGENT CONTROL</span>
            </div>
        </div>
    """)


def page_header(eyebrow, title, description):
    st.html(f"""
        <div class="casgs-page-header">
            <div class="casgs-eyebrow">{safe_text(eyebrow)}</div>
            <div class="casgs-page-title">{safe_text(title)}</div>
            <div class="casgs-page-description">{safe_text(description)}</div>
        </div>
    """)


def get_status_slug(status):
    raw = str(status).strip().lower().replace(" ", "_").replace("-", "_")
    if raw in ["approve", "approved", "normal", "pass", "passed", "eligible", "converged", "safe", "true", "complete"]:
        return "approved"
    if raw in ["hold", "rollback", "fallback", "deploying", "queued", "warning", "monitor"]:
        return "hold"
    if raw in ["reject", "rejected", "fail", "failed", "trip", "tripped", "unsafe", "not_passed", "false"]:
        return "reject"
    return "ineligible"


def status_color(status):
    slug = get_status_slug(status)
    if slug == "approved":
        return "#059669", "rgba(5, 150, 105, 0.12)"
    if slug == "hold":
        return "#D97706", "rgba(217, 119, 6, 0.12)"
    if slug == "reject":
        return "#DC2626", "rgba(220, 38, 38, 0.12)"
    return "#64748B", "rgba(100, 116, 139, 0.12)"


def render_telemetry_grid(cards):
    """
    Renders an auto-responsive CSS grid of telemetry cards.
    Cards automatically wrap to multiple balanced rows (e.g., 3 cols x 2 rows on laptops)
    and strictly prevent numerical and word fragmentation.
    """
    card_htmls = []
    status_keywords = {
        "APPROVE", "APPROVED", "HOLD", "REJECT", "NORMAL", "TRIP", "TRIPPED",
        "ROLLBACK", "FALLBACK", "ELIGIBLE", "INELIGIBLE", "CONVERGED", "UNCONVERGED",
        "PASS", "NOT PASSED", "SAFE", "UNSAFE"
    }

    for card in cards:
        label = card.get("label", "")
        value = card.get("value", "")
        unit = card.get("unit", "")
        caption = card.get("caption", "")
        accent = card.get("accent", False)
        card_type = card.get("type", None)

        val_str = str(value).strip().upper()
        is_status = card_type == "status" or (card_type is None and val_str in status_keywords)

        accent_class = " card-accent" if accent else ""

        if is_status:
            slug = get_status_slug(val_str)
            html = f"""
            <div class="telemetry-card{accent_class}">
                <div class="telemetry-label">{safe_text(label)}</div>
                <div class="telemetry-status-wrapper">
                    <span class="telemetry-status-pill pill-{slug}">
                        <span class="pill-dot"></span>
                        <span class="pill-text">{safe_text(value)}</span>
                    </span>
                </div>
                <div class="telemetry-caption">{safe_text(caption)}</div>
            </div>
            """
        else:
            color_style = "color: var(--casgs-primary);" if accent else ""
            unit_html = f'<span class="telemetry-unit">{safe_text(unit)}</span>' if unit else ""
            html = f"""
            <div class="telemetry-card{accent_class}">
                <div class="telemetry-label">{safe_text(label)}</div>
                <div class="telemetry-value-wrapper">
                    <span class="telemetry-value" style="{color_style}">
                        {safe_text(value)}{unit_html}
                    </span>
                </div>
                <div class="telemetry-caption">{safe_text(caption)}</div>
            </div>
            """
        card_htmls.append(html)

    grid_html = f'<div class="telemetry-grid">{"".join(card_htmls)}</div>'
    st.html(grid_html)


def telemetry_row(items):
    """Backward-compatible wrapper routing to the responsive grid."""
    render_telemetry_grid(items)


def telemetry_card(label, value, unit="", caption="", accent=False, card_type=None):
    """Renders a single telemetry card inside an inline grid cell."""
    render_telemetry_grid([{
        "label": label,
        "value": value,
        "unit": unit,
        "caption": caption,
        "accent": accent,
        "type": card_type
    }])


def gate_card_html(index, title, status, reason=""):
    if pd.isna(status) or not str(status).strip():
        status = "NOT EVALUATED"
    if pd.isna(reason):
        reason = ""

    slug = get_status_slug(status)
    return f"""
    <div class="gate-card">
        <div>
            <div class="gate-index">VERIFICATION GATE 0{index}</div>
            <div class="gate-title">{safe_text(title)}</div>
            <div class="gate-status-badge pill-{slug}">
                <span class="pill-dot"></span>
                <span>{safe_text(status)}</span>
            </div>
        </div>
        <div class="gate-reason">{safe_text(reason)}</div>
    </div>
    """


def verification_pipeline(candidate):
    """Renders a responsive 3-gate pipeline grid."""
    gates = [
        ("Safe Region Verification", "gate1_decision", "gate1_reason"),
        ("Certainty Assessment", "gate2_decision", "gate2_reason"),
        ("Robust Digital Twin Replay", "gate3_decision", "reason")
    ]

    gate1_decision = str(candidate.get("gate1_decision", "")).upper()
    gate2_decision = str(candidate.get("gate2_decision", "")).upper()

    cards = []
    for index, (title, dec_key, reas_key) in enumerate(gates, start=1):
        status = candidate.get(dec_key, "NOT EVALUATED")
        reason = candidate.get(reas_key, "")

        if index == 2 and gate1_decision in ["REJECT", "FAIL"]:
            status = "NOT EVALUATED"
            reason = "Blocked by Gate 1 rejection."
        elif index == 3 and (gate1_decision in ["REJECT", "FAIL"] or gate2_decision in ["HOLD", "REJECT", "FAIL"]):
            status = "NOT EVALUATED"
            reason = "Blocked by upstream gate."

        if pd.isna(status) or not str(status).strip():
            status = "NOT EVALUATED"
            reason = ""

        cards.append(gate_card_html(index, title, status, reason))

    st.html(f'<div class="gate-grid">{"".join(cards)}</div>')


def replay_matrix(replay):
    """Renders a responsive, structured digital twin replay grid."""
    if replay.empty:
        st.info("No replay cases available.")
        return

    cells = []
    for _, row in replay.iterrows():
        passed = row.get("passed")
        if pd.isna(passed):
            status = "UNKNOWN"
        else:
            status = "PASS" if str(passed).lower() in ["true", "1", "1.0"] else "FAIL"

        slug = get_status_slug(status)
        factor = number(row.get("capacitance_factor"), 2)
        seed = safe_text(row.get("seed", "N/A"))
        improvement = number(row.get("improvement_pct"), 2)
        violations = row.get("candidate_violations", 0)
        tripped = row.get("candidate_tripped", False)

        sub_info = f"Cost Imp: {improvement}%"
        if violations > 0:
            sub_info += f" • Viol: {violations}"
        if tripped:
            sub_info += " • TRIPPED"

        cells.append(f"""
            <div class="replay-cell pill-{slug}">
                <div class="replay-cell-title">C: {factor}x | Seed: {seed}</div>
                <div class="replay-cell-status">{status}</div>
                <div class="replay-cell-caption">{sub_info}</div>
            </div>
        """)

    st.html(f'<div class="replay-grid">{"".join(cells)}</div>')


def event_timeline(log, max_events=25):
    """Renders an industrial timeline for runtime protection events."""
    if log.empty:
        st.info("No runtime events recorded.")
        return

    records = log.copy()
    if "time_s" in records.columns:
        records = records.sort_values("time_s")

    events = []
    for _, row in records.head(max_events).iterrows():
        state = row.get("state")
        action = row.get("action")
        decision = row.get("decision", row.get("event"))

        if decision is not None and pd.notna(decision):
            title_text = str(decision)
        elif state is not None and pd.notna(state):
            title_text = f"{state} • {action}" if action is not None and pd.notna(action) else str(state)
        else:
            title_text = "EVENT"

        reason = row.get("reason", row.get("message", ""))
        slug = get_status_slug(title_text)
        color = "#059669" if slug == "approved" else ("#D97706" if slug == "hold" else ("#DC2626" if slug == "reject" else "#64748B"))
        time_s = number(row.get("time_s"), 4)

        events.append(f"""
            <div class="timeline-event">
                <div class="timeline-dot" style="background:{color}; box-shadow: 0 0 6px {color};"></div>
                <div class="timeline-time">t = {time_s} s</div>
                <div class="timeline-title">{safe_text(title_text)}</div>
                <div class="timeline-description">{safe_text(reason)}</div>
            </div>
        """)

    st.html("".join(events))
    if len(records) > max_events:
        st.caption(f"Showing first {max_events} of {len(records)} events. Refer to the complete audit table below.")


def section_heading(title, description=""):
    st.markdown(f"""
        <div style="margin: 18px 0 8px 0;">
            <div style="font-size: 16px; font-weight: 750; color: var(--casgs-text);">{safe_text(title)}</div>
            {f'<div style="font-size: 12.5px; color: var(--casgs-muted); margin-top: 2px;">{safe_text(description)}</div>' if description else ''}
        </div>
    """, unsafe_allow_html=True)


def dashboard_footer():
    st.markdown("""
        <div style="margin-top: 48px; padding-top: 16px; border-top: 1px solid var(--casgs-border); text-align: center; font-size: 12px; line-height: 16px; color: var(--casgs-muted);">
            CASGS RV · Certainty Aware Replay Verified Safe Gain Tuning · Offline Simulation Research Prototype · Not Certified for Physical Hardware
        </div>
    """, unsafe_allow_html=True)
