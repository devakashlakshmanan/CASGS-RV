import numpy as np
import pandas as pd
import streamlit as st

import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots

from casgs_rv.core.config import (
    V_REF,
    V_MIN,
    V_MAX,
    V_TRIP_MIN,
    V_TRIP_MAX,
    I_MAX,
    STARTUP_KP,
    STARTUP_KI
)


TEAL = "#0D9488"
CYAN = "#0284C7"
BLUE = "#2563EB"
GRAY = "#64748B"
RED = "#DC2626"
AMBER = "#D97706"
TEXT_MAIN = "#0F172A"
BORDER_COLOR = "#E2E8F0"


def style_chart(fig, height=400):
    is_dark = st.session_state.get("ui_theme", "Light") == "Dark"
    txt_col = "#F8FAFC" if is_dark else TEXT_MAIN
    grid_col = "#263449" if is_dark else BORDER_COLOR
    line_col = "#334155" if is_dark else "#CBD5E1"
    tick_col = "#94A3B8" if is_dark else GRAY
    hover_bg = "#111C2E" if is_dark else "#FFFFFF"

    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Inter, -apple-system, Segoe UI, sans-serif",
            size=11.5,
            color=txt_col
        ),
        title=dict(
            x=0.01,
            font=dict(size=14.5, weight="bold", color=txt_col)
        ),
        margin=dict(
            l=50,
            r=20,
            t=50,
            b=45
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            x=0,
            font=dict(color=txt_col)
        ),
        hovermode="x unified",
        hoverlabel=dict(
            namelength=-1,
            bgcolor=hover_bg,
            font=dict(color=txt_col, family="Inter, sans-serif"),
            bordercolor=grid_col
        ),
        uirevision="casgs-chart"
    )

    fig.update_xaxes(
        showgrid=True,
        gridcolor=grid_col,
        zeroline=False,
        showline=True,
        linecolor=line_col,
        tickfont=dict(color=tick_col),
        title_font=dict(color=txt_col)
    )

    fig.update_yaxes(
        showgrid=True,
        gridcolor=grid_col,
        zeroline=False,
        showline=True,
        linecolor=line_col,
        tickfont=dict(color=tick_col),
        title_font=dict(color=txt_col)
    )

    return fig


def render_chart(fig, height=400, key=None):
    st.plotly_chart(
        style_chart(fig, height),
        theme="streamlit",
        use_container_width=True,
        key=key,
        config={
            "displaylogo": False,
            "scrollZoom": True,
            "responsive": True,
            "toImageButtonOptions": {
                "format": "png",
                "filename": "CASGS_RV_Telemetry_Chart",
                "scale": 2
            }
        }
    )


def voltage_current_chart(
    baseline,
    adaptive,
    scenario
):
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.09,
        subplot_titles=(
            "DC-link Voltage (V)",
            "Charger Current (A)"
        )
    )

    for result, name, color in [
        (baseline, "Verified Startup PI", GRAY),
        (adaptive, "CASGS-RV", TEAL)
    ]:
        fig.add_trace(
            go.Scatter(
                x=result["time"],
                y=result["voltage"],
                name=name,
                legendgroup=name,
                line=dict(
                    color=color,
                    width=2.2
                ),
                hovertemplate="%{y:.2f} V<extra></extra>"
            ),
            row=1,
            col=1
        )

        fig.add_trace(
            go.Scatter(
                x=result["time"],
                y=result["current"],
                name=name,
                legendgroup=name,
                showlegend=False,
                line=dict(
                    color=color,
                    width=2.2
                ),
                hovertemplate="%{y:.2f} A<extra></extra>"
            ),
            row=2,
            col=1
        )

    # Shaded soft regulation band (760V - 840V)
    fig.add_hrect(
        y0=V_MIN,
        y1=V_MAX,
        fillcolor=TEAL,
        opacity=0.07,
        line_width=0,
        row=1,
        col=1
    )

    # Reference voltage 800V
    fig.add_hline(
        y=V_REF,
        line_dash="dot",
        line_color=GRAY,
        annotation_text="V_ref 800V",
        annotation_font_color=GRAY,
        row=1,
        col=1
    )

    # Soft limits
    for limit in [V_MIN, V_MAX]:
        fig.add_hline(
            y=limit,
            line_dash="dash",
            line_color=AMBER,
            row=1,
            col=1
        )

    # Hard trip limits
    for limit in [V_TRIP_MIN, V_TRIP_MAX]:
        fig.add_hline(
            y=limit,
            line_dash="dot",
            line_color=RED,
            opacity=0.75,
            row=1,
            col=1
        )

    # Current limits (+/- 45 A)
    for limit in [-I_MAX, I_MAX]:
        fig.add_hline(
            y=limit,
            line_dash="dash",
            line_color=RED,
            row=2,
            col=1
        )

    # Disturbance markers
    if hasattr(scenario, "load_step_time") and scenario.load_step_time > 0:
        fig.add_vline(
            x=scenario.load_step_time,
            line_dash="dash",
            line_color=BLUE,
            annotation_text="Load Step",
            annotation_font_color=BLUE
        )

    if hasattr(scenario, "grid_sag_pu") and scenario.grid_sag_pu < 1.0:
        fig.add_vrect(
            x0=scenario.grid_sag_start,
            x1=scenario.grid_sag_start + scenario.grid_sag_duration,
            fillcolor=AMBER,
            opacity=0.10,
            line_width=0,
            annotation_text="Grid Sag",
            annotation_font_color=AMBER
        )

    fig.update_yaxes(title_text="Voltage (V)", row=1, col=1)
    fig.update_yaxes(title_text="Current (A)", row=2, col=1)
    fig.update_xaxes(title_text="Simulation Time (s)", row=2, col=1)

    return fig


def gain_transition_chart(result):
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.10,
        subplot_titles=(
            "Proportional Gain Kp",
            "Integral Gain Ki"
        )
    )

    for row, key, color, name in [
        (1, "kp_history", BLUE, "Active Kp"),
        (2, "ki_history", TEAL, "Active Ki")
    ]:
        fig.add_trace(
            go.Scatter(
                x=result["time"],
                y=result[key],
                name=name,
                line=dict(
                    color=color,
                    width=2.4,
                    shape="hv"
                ),
                hovertemplate="%{y:.4f}<extra></extra>"
            ),
            row=row,
            col=1
        )

    fig.update_xaxes(title_text="Simulation Time (s)", row=2, col=1)
    fig.update_yaxes(title_text="Kp", row=1, col=1)
    fig.update_yaxes(title_text="Ki", row=2, col=1)

    return fig


def certainty_gauge(
    value,
    title,
    threshold=0.70
):
    fig = go.Figure()

    try:
        val = float(value)
    except (TypeError, ValueError):
        val = np.nan

    if not np.isfinite(val):
        fig.add_annotation(
            text="Not Evaluated",
            x=0.5,
            y=0.5,
            showarrow=False,
            font=dict(size=13, color=GRAY)
        )
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
    else:
        percentage = val * 100
        color = TEAL if val >= threshold else AMBER

        fig.add_trace(
            go.Indicator(
                mode="gauge+number",
                value=percentage,
                number=dict(
                    suffix="%",
                    valueformat=".1f",
                    font=dict(family="JetBrains Mono, Consolas, monospace", size=22, color=TEXT_MAIN)
                ),
                gauge=dict(
                    axis=dict(range=[0, 100], tickwidth=1, tickcolor=GRAY, tickfont=dict(color=GRAY)),
                    bar=dict(color=color),
                    bgcolor="rgba(0,0,0,0)",
                    borderwidth=0,
                    steps=[
                        dict(
                            range=[0, threshold * 100],
                            color="rgba(217, 119, 6, 0.12)"
                        ),
                        dict(
                            range=[threshold * 100, 100],
                            color="rgba(13, 148, 136, 0.14)"
                        )
                    ],
                    threshold=dict(
                        line=dict(color=RED, width=2.5),
                        thickness=0.8,
                        value=threshold * 100
                    )
                )
            )
        )

    fig.update_layout(
        title=dict(
            text=f"<b>{title}</b><br><span style='font-size:10.5px;color:{GRAY};'>Threshold: {threshold*100:.0f}%</span>",
            x=0.5,
            xanchor="center",
            font=dict(size=12, color=TEXT_MAIN)
        ),
        height=210,
        margin=dict(l=20, r=20, t=50, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)"
    )

    return fig


def safe_region_chart(
    safe_gains,
    unsafe_gains,
    candidate=None
):
    fig = go.Figure()

    if not unsafe_gains.empty:
        fig.add_trace(
            go.Scatter(
                x=unsafe_gains["kp"],
                y=unsafe_gains["ki"],
                mode="markers",
                name="Rejected Offline Samples",
                marker=dict(
                    color=RED,
                    size=6,
                    opacity=0.45
                ),
                hovertemplate="Unsafe Kp: %{x:.3f}, Ki: %{y:.1f}<extra></extra>"
            )
        )

    if not safe_gains.empty:
        fig.add_trace(
            go.Scatter(
                x=safe_gains["kp"],
                y=safe_gains["ki"],
                mode="markers",
                name="Verified Safe Samples",
                marker=dict(
                    color=TEAL,
                    size=8,
                    symbol="circle",
                    opacity=0.85
                ),
                hovertemplate="Safe Kp: %{x:.3f}, Ki: %{y:.1f}<extra></extra>"
            )
        )

    # Reference Startup PI gains
    fig.add_trace(
        go.Scatter(
            x=[STARTUP_KP],
            y=[STARTUP_KI],
            mode="markers",
            name="Startup PI (Reference)",
            marker=dict(
                color=BLUE,
                size=11,
                symbol="square",
                line=dict(width=1.5, color="#FFFFFF")
            ),
            hovertemplate="Startup Kp: %{x:.4f}, Ki: %{y:.2f}<extra></extra>"
        )
    )

    if candidate is not None:
        kp = candidate.get("proposed_kp", candidate.get("kp"))
        ki = candidate.get("proposed_ki", candidate.get("ki"))

        if pd.notna(kp) and pd.notna(ki):
            fig.add_trace(
                go.Scatter(
                    x=[float(kp)],
                    y=[float(ki)],
                    mode="markers",
                    name="Proposed Candidate",
                    marker=dict(
                        color=AMBER,
                        size=14,
                        symbol="diamond",
                        line=dict(width=2, color="#FFFFFF")
                    ),
                    hovertemplate="Proposed Kp: %{x:.4f}, Ki: %{y:.2f}<extra></extra>"
                )
            )

        vkp = candidate.get("verified_kp")
        vki = candidate.get("verified_ki")
        if pd.notna(vkp) and pd.notna(vki) and (vkp != kp or vki != ki):
            fig.add_trace(
                go.Scatter(
                    x=[float(vkp)],
                    y=[float(vki)],
                    mode="markers",
                    name="Verified (Projected)",
                    marker=dict(
                        color=CYAN,
                        size=15,
                        symbol="star",
                        line=dict(width=2, color="#FFFFFF")
                    ),
                    hovertemplate="Projected Kp: %{x:.4f}, Ki: %{y:.2f}<extra></extra>"
                )
            )

    fig.update_layout(
        title="Empirical Safe Region & Candidate Gain Map",
        xaxis_title="Proportional Gain Kp",
        yaxis_title="Integral Gain Ki",
        height=410
    )

    return fig


def benchmark_chart(df, metric, title):
    ordered = df.sort_values(metric)
    colors = [
        TEAL if method == "CASGS-RV"
        else GRAY
        for method in ordered["method"]
    ]

    is_int = np.issubdtype(ordered[metric].dtype, np.integer) or all(float(x).is_integer() for x in ordered[metric])
    template = "%{text:.0f}" if is_int else "%{text:.4g}"

    fig = go.Figure(
        go.Bar(
            x=ordered[metric],
            y=ordered["method"],
            orientation="h",
            marker_color=colors,
            text=ordered[metric],
            texttemplate=template,
            textposition="auto"
        )
    )

    fig.update_layout(
        title=title,
        xaxis_title=title,
        yaxis_title=None,
        showlegend=False,
        height=320,
        margin=dict(l=145, r=25, t=45, b=40)
    )

    return fig


def ablation_chart(df):
    fig = go.Figure()

    for column, label, color in [
        (
            "beneficial_acceptances",
            "Beneficial Acceptances",
            TEAL
        ),
        (
            "unsafe_acceptances",
            "Unsafe Acceptances",
            RED
        ),
        (
            "beneficial_rejections",
            "Beneficial Rejections",
            AMBER
        )
    ]:
        if column in df.columns:
            fig.add_trace(
                go.Bar(
                    x=df["configuration"],
                    y=df[column],
                    name=label,
                    marker_color=color,
                    text=df[column],
                    textposition="auto"
                )
            )

    fig.update_layout(
        title="Gate Ablation Verification Outcomes",
        barmode="group",
        yaxis_title="Candidate Count",
        height=360,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            x=0
        )
    )

    return fig



def safe_region_3d_chart(
    safe_gains,
    unsafe_gains,
    candidate=None,
    kp_history=None,
    ki_history=None,
    mode="cost",
    gp_surface=None,
):
    """
    Interactive 3D Gain Region Visualization (Tasks 26-28).
    X: Kp, Y: Ki, Z: Measured/Predicted Cost or GP Uncertainty.
    Clearly separates empirical samples from GP surrogate surface.
    """
    is_dark = st.session_state.get("ui_theme", "Light") == "Dark"
    txt_col = "#F8FAFC" if is_dark else TEXT_MAIN
    grid_col = "#263449" if is_dark else "#CBD5E1"
    bg_col = "rgba(17, 28, 46, 0.5)" if is_dark else "rgba(241, 245, 249, 0.6)"

    fig = go.Figure()
    z_label = "GP Uncertainty (log-std)" if mode == "uncertainty" else "Performance Cost"

    # Optional read-only GP surrogate surface
    if gp_surface is not None and gp_surface.get("kp_grid") is not None:
        z_grid = gp_surface["unc_grid"] if mode == "uncertainty" else gp_surface["cost_grid"]
        fig.add_trace(
            go.Surface(
                x=gp_surface["kp_grid"],
                y=gp_surface["ki_grid"],
                z=z_grid,
                colorscale="Teal" if mode != "uncertainty" else "Amber",
                opacity=0.38,
                showscale=True,
                name="GP Surrogate Surface (Not Formal Proof)",
                colorbar=dict(title=z_label, len=0.6),
                hovertemplate="Kp: %{x:.3f}<br>Ki: %{y:.1f}<br>GP: %{z:.3f}<extra>GP Surrogate</extra>",
            )
        )

    if not unsafe_gains.empty and "mean_cost" in unsafe_gains.columns and mode != "uncertainty":
        z_unsafe = np.clip(pd.to_numeric(unsafe_gains["mean_cost"], errors="coerce").fillna(1.0), 0.0, 20.0)
        fig.add_trace(
            go.Scatter3d(
                x=unsafe_gains["kp"],
                y=unsafe_gains["ki"],
                z=z_unsafe,
                mode="markers",
                name="Known Unsafe Samples (Measured)",
                marker=dict(color=RED, size=3.5, opacity=0.45),
                hovertemplate="Unsafe Kp: %{x:.3f}<br>Ki: %{y:.1f}<br>Measured Cost: %{z:.3f}<extra></extra>",
            )
        )

    if not safe_gains.empty:
        if mode == "uncertainty" and gp_surface is not None:
            z_safe = np.full(len(safe_gains), 0.05)
        elif "mean_cost" in safe_gains.columns:
            z_safe = pd.to_numeric(safe_gains["mean_cost"], errors="coerce").fillna(0.5)
        else:
            z_safe = np.zeros(len(safe_gains))

        fig.add_trace(
            go.Scatter3d(
                x=safe_gains["kp"],
                y=safe_gains["ki"],
                z=z_safe,
                mode="markers",
                name="Verified Safe Samples (Empirical)",
                marker=dict(color=TEAL, size=5.5, opacity=0.90),
                hovertemplate="Safe Kp: %{x:.3f}<br>Ki: %{y:.1f}<br>Cost: %{z:.4f}<extra></extra>",
            )
        )

    # Startup PI reference
    z_start = 0.5
    if not safe_gains.empty and "mean_cost" in safe_gains.columns:
        z_start = float(pd.to_numeric(safe_gains["mean_cost"], errors="coerce").median())
    fig.add_trace(
        go.Scatter3d(
            x=[STARTUP_KP],
            y=[STARTUP_KI],
            z=[z_start],
            mode="markers",
            name="Startup PI (Reference)",
            marker=dict(color=BLUE, size=7, symbol="square"),
            hovertemplate="Startup Kp: %{x:.4f}<br>Ki: %{y:.2f}<extra></extra>",
        )
    )

    if candidate is not None:
        kp = candidate.get("proposed_kp", candidate.get("kp"))
        ki = candidate.get("proposed_ki", candidate.get("ki"))
        z_cand = candidate.get("uncertainty_log") if mode == "uncertainty" else candidate.get("predicted_cost", z_start)
        if kp is not None and ki is not None and pd.notna(kp) and pd.notna(ki):
            fig.add_trace(
                go.Scatter3d(
                    x=[float(kp)],
                    y=[float(ki)],
                    z=[float(z_cand) if z_cand is not None and pd.notna(z_cand) else z_start],
                    mode="markers",
                    name="Proposed Candidate (GP Predicted)",
                    marker=dict(color=AMBER, size=9, symbol="diamond"),
                    hovertemplate="Candidate Kp: %{x:.4f}<br>Ki: %{y:.2f}<br>Z: %{z:.4f}<extra></extra>",
                )
            )

    if kp_history and ki_history and len(kp_history) > 1:
        # Plot unique gain steps along deployment trajectory
        pts = [(kp_history[0], ki_history[0])]
        for kpv, kiv in zip(kp_history, ki_history):
            if abs(kpv - pts[-1][0]) > 1e-6 or abs(kiv - pts[-1][1]) > 1e-6:
                pts.append((kpv, kiv))
        if len(pts) > 1:
            fig.add_trace(
                go.Scatter3d(
                    x=[p[0] for p in pts],
                    y=[p[1] for p in pts],
                    z=[z_start] * len(pts),
                    mode="lines+markers",
                    name="Actual Gain Deployment Trajectory",
                    line=dict(color="#059669", width=5),
                    marker=dict(color="#059669", size=4),
                )
            )

    fig.update_layout(
        title="Interactive 3D Gain Space (Empirical Samples & GP Surrogate)",
        height=500,
        margin=dict(l=0, r=0, t=45, b=0),
        scene=dict(
            xaxis=dict(title="Kp", gridcolor=grid_col, backgroundcolor=bg_col, color=txt_col),
            yaxis=dict(title="Ki", gridcolor=grid_col, backgroundcolor=bg_col, color=txt_col),
            zaxis=dict(title=z_label, gridcolor=grid_col, backgroundcolor=bg_col, color=txt_col),
        ),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, font=dict(color=txt_col)),
    )
    return fig
