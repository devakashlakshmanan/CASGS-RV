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


def load_styles():
    css_path = ROOT / "assets" / "styles.css"
    css = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    if st.session_state.get("ui_theme", "Light") == "Dark":
        css += """
        :root {
            --casgs-primary: #14B8A6;
            --casgs-bg: #080F1C;
            --casgs-surface: #111C2E;
            --casgs-surface-raised: #17243A;
            --casgs-border: #263449;
            --casgs-border-subtle: #1E293B;
            --casgs-text: #F8FAFC;
            --casgs-muted: #94A3B8;
        }
        .stApp, [data-testid="stAppViewContainer"] {
            background-color: #080F1C !important;
            color: #F8FAFC !important;
        }
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {
            background-color: #111C2E !important;
            border-right-color: #263449 !important;
        }
        .casgs-page-header, .casgs-card, .telemetry-card, .gate-card, .replay-cell,
        [data-testid="stPlotlyChart"], [data-testid="stForm"], [data-testid="stDataFrame"] {
            background: #111C2E !important;
            border-color: #263449 !important;
            color: #F8FAFC !important;
        }
        .sidebar-spec-panel, .sidebar-theme-guide {
            background: #0F172A !important;
            border-color: #263449 !important;
        }
        .sidebar-spec-row { border-bottom-color: #1E293B !important; }
        .status-indicator { color: #F8FAFC !important; }
        """
    st.html(f"<style>{css}</style>")


def brand():
    st.html("""
        <div class="casgs-brand">
            <div class="casgs-logo-icon">⚡</div>
            <div class="casgs-brand-text">
                <span class="casgs-brand-title">CASGS-RV</span>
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
        <div style="margin-top: 36px; padding-top: 14px; border-top: 1px solid var(--casgs-border); text-align: center; font-size: 11px; color: var(--casgs-muted);">
            CASGS-RV • Certainty-Aware Replay-Verified Safe Gain Tuning • Offline Simulation Research Prototype • Not Certified for Physical Hardware
        </div>
    """, unsafe_allow_html=True)
