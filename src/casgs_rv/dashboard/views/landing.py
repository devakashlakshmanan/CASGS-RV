"""Landing Page: Standalone industrial overview with slide-open navigation drawer."""
import html
import json
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

from casgs_rv.core.config import (
    C_NOMINAL,
    DT,
    GATE2_CERTAINTY_THRESHOLD,
    I_MAX,
    P_RATED,
    V_MAX,
    V_MIN,
    V_REF,
    V_TRIP_MAX,
    V_TRIP_MIN,
)
from casgs_rv.dashboard.navigation import LAB_PAGES


def _svg_icon(path_d: str, size: int = 20, color: str = "#15803D") -> str:
    c = color.replace("#", "%23")
    return (
        f'<img src="data:image/svg+xml;utf8,'
        f'<svg xmlns=\'http://www.w3.org/2000/svg\' width=\'{size}\' height=\'{size}\' fill=\'{c}\' viewBox=\'0 0 256 256\'>'
        f'<path d=\'{path_d}\'/></svg>" width="{size}" height="{size}" alt="" style="display:block;" />'
    )


# Inline Phosphor Icons rendered via SVG data URI (immune to HTML sanitizer stripping)
ICON_SHIELD = _svg_icon(
    "M208,40H48A16,16,0,0,0,32,56v58.77c0,89.49,75.76,119.3,91.21,124.4a15.32,15.32,0,0,0,9.58,0C148.24,234.07,224,204.26,224,114.77V56A16,16,0,0,0,208,40Zm0,74.77c0,78.22-64.79,104.06-80,109.16-15.21-5.1-80-30.94-80-109.16V56H208ZM88.34,136.34a8,8,0,0,1,11.32-11.32L112,137.37l44.34-44.35a8,8,0,0,1,11.32,11.32l-50,50a8,8,0,0,1-11.32,0Z"
)

ICON_PULSE = _svg_icon(
    "M240,128a8,8,0,0,1-8,8H196.94l-29.8,74.49a8,8,0,0,1-14.92-.16L104.24,69.67,79.42,131.6A8,8,0,0,1,72,136H24a8,8,0,0,1,0-16H66.58L97.14,43.6a8,8,0,0,1,14.92.16L160,184.45l24.41-61a8,8,0,0,1,7.42-5H232A8,8,0,0,1,240,128Z"
)

ICON_CPU = _svg_icon(
    "M232,120h-16V96h16a8,8,0,0,0,0-16H216V56a16,16,0,0,0-16-16H176V24a8,8,0,0,0-16,0V40H136V24a8,8,0,0,0-16,0V40H96V24a8,8,0,0,0-16,0V40H56A16,16,0,0,0,40,56V80H24a8,8,0,0,0,0,16H40v24H24a8,8,0,0,0,0,16H40v24H24a8,8,0,0,0,0,16H40v24a16,16,0,0,0,16,16H80v16a8,8,0,0,0,16,0V216h24v16a8,8,0,0,0,16,0V216h24v16a8,8,0,0,0,16,0V216h24a16,16,0,0,0,16-16V176h16a8,8,0,0,0,0-16H216V136h16a8,8,0,0,0,0-16Zm-32,80H56V56H200ZM160,96v64H96V96Zm-16,16H112v32h32Z"
)

ICON_BRANCH = _svg_icon(
    "M216,64a32,32,0,1,0-40,31v17a8,8,0,0,1-8,8H88a24,24,0,0,0-16,6.14V95a32,32,0,1,0-16,0v66a32,32,0,1,0,16,0V144a8,8,0,0,1,8-8h88a24,24,0,0,0,24-24V95A32,32,0,0,0,216,64ZM64,48A16,16,0,1,1,48,64,16,16,0,0,1,64,48Zm0,160a16,16,0,1,1,16-16A16,16,0,0,1,64,208ZM184,80a16,16,0,1,1,16-16A16,16,0,0,1,184,80Z"
)

ICON_BOLT = _svg_icon(
    "M215.79,118.17a8,8,0,0,0-5-5.66L153.18,90.9l14.66-73.33a8,8,0,0,0-13.69-7l-112,120a8,8,0,0,0,3,13l57.63,21.61L88.16,238.43a8,8,0,0,0,13.69,7l112-120A8,8,0,0,0,215.79,118.17ZM109.37,214l10.47-52.38a8,8,0,0,0-5-9.06L62,132.71l84.62-90.66L136.16,94.43a8,8,0,0,0,5,9.06l52.8,19.8Z",
    size=18,
)


def _navigate(target_page: str):
    st.session_state.lp_nav_open = False
    st.session_state.active_page = target_page
    st.rerun()


def _render_slide_navigation():
    """Single unified top navigation bar with slide-open laboratory drawer."""
    nav_open = st.session_state.get("lp_nav_open", False)

    c_brand, c_links, c_toggle = st.columns([1.8, 3.2, 1.2], vertical_alignment="center")

    with c_brand:
        st.html(f"""
        <div class="lp-nav-brand" id="top">
            <span style="color: var(--casgs-primary); display: inline-flex;">{ICON_BOLT}</span>
            <span class="title-3" style="color: var(--casgs-text);">CASGS RV</span>
            <span class="lp-nav-pill caption-4">Control Platform</span>
        </div>
        """)

    with c_links:
        st.html("""
        <div class="lp-nav-links" style="justify-content: center;">
            <a class="lp-nav-link caption-1" href="#problem">Architecture</a>
            <a class="lp-nav-link caption-1" href="#benefits">Safeguards</a>
            <a class="lp-nav-link caption-1" href="#how-it-works">Workflow</a>
            <a class="lp-nav-link caption-1" href="#proof">Live Status</a>
            <a class="lp-nav-link caption-1" href="#faq">FAQ</a>
        </div>
        """)

    with c_toggle:
        btn_label = "✕ Close menu" if nav_open else "☰ Open menu"
        if st.button(btn_label, key="lp_nav_toggle", type="primary", use_container_width=True):
            st.session_state.lp_nav_open = not nav_open
            st.rerun()

    st.html('<div style="height: 1px; background: var(--casgs-border); margin: 12px 0 8px 0;"></div>')

    if st.session_state.get("lp_nav_open", False):
        st.html("""
        <div class="lp-drawer-panel">
            <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 4px;">
                Laboratory Modules
            </div>
            <div class="title-3" style="color: var(--casgs-text);">
                Select any workspace module to launch with 3D transition
            </div>
        </div>
        """)
        lab_keys = list(LAB_PAGES.keys())
        cols = st.columns(4)
        for idx, key in enumerate(lab_keys):
            with cols[idx % 4]:
                if st.button(LAB_PAGES[key]["title"], key=f"lp_drawer_btn_{idx}", use_container_width=True):
                    _navigate(key)


def _render_tagline_reveal(is_dark: bool = False):
    """Mandatory B11 tagline reveal section using IntersectionObserver."""
    base_color = "#0B2B1A"
    muted_rgba = "rgba(11, 43, 26, 0.28)"
    bg_color = "#F6FBF7"
    border_color = "#D3EBDD"

    lines = [
        "AI proposes candidate gains.",
        "Three gates verify the physics.",
        "Deterministic control executes.",
    ]

    word_spans = []
    idx = 0
    for line in lines:
        words_html = []
        for word in line.split(" "):
            safe_w = html.escape(word)
            words_html.append(
                f'<span class="tr-word" data-idx="{idx}" style="transition-delay: {min(idx * 55, 660)}ms;">{safe_w}</span>'
            )
            idx += 1
        word_spans.append(f'<div class="tr-line">{" ".join(words_html)}</div>')

    reveal_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8" />
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Geist:wght@600&display=swap" rel="stylesheet">
    <style>
        html, body {{
            margin: 0;
            padding: 0;
            background: {bg_color};
            font-family: "Geist", sans-serif;
            overflow: hidden;
            -webkit-user-select: none;
            user-select: none;
        }}
        .tr-wrap {{
            max-width: 1200px;
            margin: 0 auto;
            padding: 48px 16px;
            border-top: 1px solid {border_color};
            border-bottom: 1px solid {border_color};
        }}
        .tr-box {{
            max-width: 680px;
        }}
        .tr-line {{
            font-size: 48px;
            line-height: 48px;
            font-weight: 600;
            letter-spacing: -0.025em;
            margin-bottom: 12px;
            text-wrap: balance;
        }}
        .tr-line:last-child {{
            margin-bottom: 0;
        }}
        .tr-word {{
            display: inline-block;
            color: {muted_rgba};
            transition: color 600ms cubic-bezier(0.22, 1, 0.36, 1), transform 600ms cubic-bezier(0.22, 1, 0.36, 1);
            transform: translateY(4px);
        }}
        .tr-word.active {{
            color: {base_color};
            transform: translateY(0);
        }}
        @media (max-width: 720px) {{
            .tr-line {{
                font-size: 30px;
                line-height: 36px;
            }}
        }}
        @media (prefers-reduced-motion: reduce) {{
            .tr-word {{
                color: {base_color};
                transform: none;
                transition: none;
            }}
        }}
    </style>
    </head>
    <body>
        <section class="tr-wrap" aria-label="Core architecture statement">
            <div class="tr-box" id="tagline-box">
                {''.join(word_spans)}
            </div>
        </section>
        <script>
            (function() {{
                var box = document.getElementById('tagline-box');
                var words = Array.prototype.slice.call(document.querySelectorAll('.tr-word'));
                var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
                if (reduceMotion) {{
                    words.forEach(function(w) {{ w.classList.add('active'); }});
                    return;
                }}
                if ('IntersectionObserver' in window) {{
                    var observer = new IntersectionObserver(function(entries) {{
                        entries.forEach(function(entry) {{
                            if (entry.isIntersecting) {{
                                words.forEach(function(w) {{ w.classList.add('active'); }});
                                observer.unobserve(entry.target);
                            }}
                        }});
                    }}, {{ threshold: 0.25 }});
                    observer.observe(box);
                }} else {{
                    words.forEach(function(w) {{ w.classList.add('active'); }});
                }}
            }})();
        </script>
    </body>
    </html>
    """
    components.html(reveal_html, height=270, scrolling=False)


def _render_3d_charger_viewer():
    """Embed the standalone Three.js Inside-View Charger Explorer (no CDN)."""
    root_dir = Path(__file__).resolve().parents[4]
    bundle_path = root_dir / "viewer" / "viewer.bundle.js"
    data_path = root_dir / "viewer" / "data.json"
    if not bundle_path.exists() or not data_path.exists():
        return
    bundle_js = bundle_path.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
    data_json = data_path.read_text(encoding="utf-8").replace("</script>", "<\\/script>")
    viewer_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>html, body {{ margin: 0; padding: 0; background: #F6FBF7; overflow: hidden; }}</style>
</head>
<body>
  <div id="casgs-viewer-embed"></div>
  <script>{bundle_js}</script>
  <script>
    (function() {{
      var bundle = {data_json};
      var def = bundle.defaultScenario || Object.keys(bundle.scenarios)[0];
      if (window.CASGSScene) {{
        window.CASGSScene.init("casgs-viewer-embed", bundle.scenarios[def], {{ scenarios: bundle.scenarios }});
      }}
    }})();
  </script>
</body>
</html>"""
    st.html("""
    <section class="lp-section" id="explorer-3d" style="padding-bottom: 16px;">
        <div class="lp-section-header" style="margin-bottom: 16px;">
            <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase; margin-bottom: 8px;">Interactive 3D Hardware & Inside View</div>
            <h2 class="heading-3" style="color: var(--casgs-text);">Explore every module inside the 30 kW charger</h2>
        </div>
    </section>
    """)
    components.html(viewer_html, height=710, scrolling=False)


def render_landing_page():
    is_dark = st.session_state.get("ui_theme", "Light") == "Dark"
    sim_data = st.session_state.get("simulation_result")

    # Separated slide-open navigation bar
    _render_slide_navigation()

    # HERO SECTION (Above the fold: Headline, Subheadline, 1 Primary CTA, 1 Proof Signal, Hero Visual)
    col_hero_left, col_hero_right = st.columns([1.15, 0.85], gap="large")

    with col_hero_left:
        st.html("""
        <div style="padding-top: 24px;">
            <h1 class="heading-1 lp-hero-heading">
                Verify AI gains before<br>they touch the DC link
            </h1>
            <p class="body-3 lp-hero-sub">
                CASGS RV pairs a deterministic 0.1 ms PI inner loop with a Gaussian Process optimizer
                gated by empirical safe regions, certainty thresholds, and nine case Digital Twin replay.
            </p>
        </div>
        """)

        if st.button("Launch Control Lab", type="primary", key="lp_hero_cta"):
            _navigate("Interactive 3D Control Laboratory")

        if sim_data is not None:
            approval = sim_data.get("approval", {})
            decision = html.escape(str(approval.get("decision", "READY")))
            proof_text = (
                f'Latest lab run: <b class="mono">{decision}</b> · '
                f'<b class="mono">{DT * 1000:.1f} ms</b> control step'
            )
        else:
            proof_text = (
                f'Three sequential verification gates · '
                f'<b class="mono">{DT * 1000:.1f} ms</b> deterministic control loop'
            )

        st.html(f"""
        <div class="lp-proof-line">
            <span style="color: var(--casgs-primary); display: inline-flex;">{ICON_SHIELD}</span>
            <span class="caption-1">{proof_text}</span>
        </div>
        """)

    with col_hero_right:
        st.html(f"""
        <div class="lp-schematic-card" aria-label="System specification and gate architecture">
            <div class="lp-schematic-header">
                <div>
                    <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase;">Supervisory Architecture</div>
                    <div class="title-2" style="color: var(--casgs-text); margin-top: 2px;">30 kW · {V_REF:g} V DC Link</div>
                </div>
                <div class="caption-3 mono" style="color: var(--casgs-muted);">SIL VERIFIED</div>
            </div>
            <div class="lp-schematic-row">
                <div>
                    <div class="body-4" style="color: var(--casgs-text);">Gate 1 · Empirical Safe Region</div>
                    <div class="caption-2" style="color: var(--casgs-muted);">Bounded Kp and Ki clearance check</div>
                </div>
                <span class="caption-3 mono" style="color: var(--casgs-primary);">PASS / PROJ</span>
            </div>
            <div class="lp-schematic-row">
                <div>
                    <div class="body-4" style="color: var(--casgs-text);">Gate 2 · Certainty Assessment</div>
                    <div class="caption-2" style="color: var(--casgs-muted);">GP epistemic confidence floor</div>
                </div>
                <span class="caption-3 mono" style="color: var(--casgs-primary);">>= {GATE2_CERTAINTY_THRESHOLD:.2f}</span>
            </div>
            <div class="lp-schematic-row">
                <div>
                    <div class="body-4" style="color: var(--casgs-text);">Gate 3 · Digital Twin Replay</div>
                    <div class="caption-2" style="color: var(--casgs-muted);">9 stress cases (±15% C × 3 seeds)</div>
                </div>
                <span class="caption-3 mono" style="color: var(--casgs-primary);">APPROVE / HOLD</span>
            </div>
            <div class="lp-schematic-row">
                <div>
                    <div class="body-4" style="color: var(--casgs-text);">Protection Envelope</div>
                    <div class="caption-2" style="color: var(--casgs-muted);">Soft {V_MIN:g} to {V_MAX:g} V · Trip {V_TRIP_MIN:g} to {V_TRIP_MAX:g} V</div>
                </div>
                <span class="caption-3 mono" style="color: var(--casgs-text);">±{I_MAX:g} A</span>
            </div>
        </div>
        """)

    # PROBLEM TO SOLUTION SECTION
    st.html("""
    <section class="lp-section" id="problem">
        <div class="lp-section-header">
            <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase; margin-bottom: 8px;">Problem and Solution</div>
            <h2 class="heading-3" style="color: var(--casgs-text);">Fixed gains drift. Unverified AI trips.</h2>
            <p class="body-3" style="color: var(--casgs-muted); margin-top: 12px;">
                DC link capacitance ages by up to 30% while charging steps hit 30 kW. Static PI gains lose margin,
                yet letting a Gaussian Process model write gains directly risks crossing the 720 to 880 V trip band.
            </p>
        </div>
        <div class="lp-grid-2">
            <div class="lp-card">
                <div class="lp-icon-box">""" + ICON_PULSE + """</div>
                <div class="title-2" style="color: var(--casgs-text);">Without verification gates</div>
                <p class="body-6" style="color: var(--casgs-muted); margin-top: 8px;">
                    Unconstrained GP recommendations chase minimum tracking error in unfamiliar operating regions,
                    producing aggressive gains that overshoot voltage limits and trigger protective shutdowns.
                </p>
            </div>
            <div class="lp-card">
                <div class="lp-icon-box">""" + ICON_SHIELD + """</div>
                <div class="title-2" style="color: var(--casgs-text);">With CASGS RV supervisory gating</div>
                <p class="body-6" style="color: var(--casgs-muted); margin-top: 8px;">
                    Every proposed gain pair is checked against empirical safe boundaries, scored for epistemic certainty,
                    and simulated across nine twin perturbations before a rate limited bumpless transfer begins.
                </p>
            </div>
        </div>
    </section>
    """)

    # MANDATORY TAGLINE REVEAL SECTION (B11)
    _render_tagline_reveal(is_dark)

    # BENEFITS SECTION (Capability-focused, no redundant static number tiles)
    st.html(f"""
    <section class="lp-section" id="benefits">
        <div class="lp-section-header">
            <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase; margin-bottom: 8px;">Core Safeguards</div>
            <h2 class="heading-3" style="color: var(--casgs-text);">Tighter regulation with verified safety</h2>
        </div>
        <div class="lp-grid-4">
            <div class="lp-card">
                <div class="lp-icon-box">{ICON_SHIELD}</div>
                <div class="title-3" style="color: var(--casgs-text); margin-bottom: 8px;">Empirical Safe Region</div>
                <p class="body-6" style="color: var(--casgs-muted); margin: 0;">
                    Gate 1 screens every AI gain proposal against validated safe and unsafe gain boundaries before evaluation continues.
                </p>
            </div>
            <div class="lp-card">
                <div class="lp-icon-box">{ICON_CPU}</div>
                <div class="title-3" style="color: var(--casgs-text); margin-bottom: 8px;">Epistemic Certainty</div>
                <p class="body-6" style="color: var(--casgs-muted); margin: 0;">
                    Gate 2 scores GP uncertainty, region margin, and sensor health, issuing an automatic HOLD when confidence is low.
                </p>
            </div>
            <div class="lp-card">
                <div class="lp-icon-box">{ICON_PULSE}</div>
                <div class="title-3" style="color: var(--casgs-text); margin-bottom: 8px;">Digital Twin Replay</div>
                <p class="body-6" style="color: var(--casgs-muted); margin: 0;">
                    Gate 3 tests candidate gains on an RLS calibrated twin across capacitance and noise perturbations prior to approval.
                </p>
            </div>
            <div class="lp-card">
                <div class="lp-icon-box">{ICON_BRANCH}</div>
                <div class="title-3" style="color: var(--casgs-text); margin-bottom: 8px;">Bumpless Transfer</div>
                <p class="body-6" style="color: var(--casgs-muted); margin: 0;">
                    Approved gains ramp in with integrator alignment while runtime monitors enforce immediate rollback on oscillation.
                </p>
            </div>
        </div>
    </section>
    """)

    # HOW IT WORKS (3 Steps)
    st.html("""
    <section class="lp-section" id="how-it-works">
        <div class="lp-section-header">
            <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase; margin-bottom: 8px;">Workflow</div>
            <h2 class="heading-3" style="color: var(--casgs-text);">Three stages from plant disturbance to approved gain</h2>
        </div>
        <div class="lp-grid-3">
            <div class="lp-card">
                <div class="caption-3 mono" style="color: var(--casgs-primary); margin-bottom: 8px;">STEP 01</div>
                <div class="title-2" style="color: var(--casgs-text);">Estimate and validate capacitance</div>
                <p class="body-6" style="color: var(--casgs-muted); margin-top: 8px;">
                    Noise robust Recursive Least Squares tracks DC link capacitance from voltage and current samples,
                    then independent validation confirms the estimate before any AI proposal runs.
                </p>
            </div>
            <div class="lp-card">
                <div class="caption-3 mono" style="color: var(--casgs-primary); margin-bottom: 8px;">STEP 02</div>
                <div class="title-2" style="color: var(--casgs-text);">Propose and pass three safety gates</div>
                <p class="body-6" style="color: var(--casgs-muted); margin-top: 8px;">
                    The GP cost model shortlists candidate Kp and Ki pairs. Each candidate must clear empirical bounds,
                    the 0.70 certainty floor, and nine Digital Twin stress simulations.
                </p>
            </div>
            <div class="lp-card">
                <div class="caption-3 mono" style="color: var(--casgs-primary); margin-bottom: 8px;">STEP 03</div>
                <div class="title-2" style="color: var(--casgs-text);">Deploy bumplessly and monitor</div>
                <p class="body-6" style="color: var(--casgs-muted); margin-top: 8px;">
                    Approved gains ramp in with integrator state alignment to prevent current spikes.
                    If runtime monitors detect oscillation, gains roll back to proven startup values.
                </p>
            </div>
        </div>
    </section>
    """)

    # LIVE VERIFICATION STATUS SECTION (No static CSV data)
    st.html("""
    <section class="lp-section" id="proof">
        <div class="lp-section-header">
            <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase; margin-bottom: 8px;">Live Verification</div>
            <h2 class="heading-3" style="color: var(--casgs-text);">Run live closed loop simulation</h2>
            <p class="body-3" style="color: var(--casgs-muted); margin-top: 12px;">
                Execute a live ODE simulation, RLS capacitance identification, and three gate Digital Twin replay directly inside the Control Lab.
            </p>
        </div>
    </section>
    """)

    if sim_data is not None:
        approval = sim_data.get("approval", {})
        b_met = sim_data.get("baseline_metrics", {})
        a_met = sim_data.get("adaptive_metrics", {})
        st.html(f"""
        <div class="lp-grid-3">
            <div class="lp-card">
                <div class="caption-3" style="color: var(--casgs-muted);">Latest Gate Decision</div>
                <div class="heading-5 mono lp-metric-val">{html.escape(str(approval.get("decision", "N/A")))}</div>
                <p class="body-6" style="color: var(--casgs-muted);">{html.escape(str(approval.get("reason", "")))}</p>
            </div>
            <div class="lp-card">
                <div class="caption-3" style="color: var(--casgs-muted);">Baseline Startup IAE</div>
                <div class="heading-5 mono lp-metric-val">{b_met.get("iae", 0.0):.3f}</div>
                <p class="body-6" style="color: var(--casgs-muted);">Fixed startup PI controller</p>
            </div>
            <div class="lp-card">
                <div class="caption-3" style="color: var(--casgs-muted);">CASGS RV IAE</div>
                <div class="heading-5 mono lp-metric-val">{a_met.get("iae", 0.0):.3f}</div>
                <p class="body-6" style="color: var(--casgs-muted);">Verified adaptive controller</p>
            </div>
        </div>
        """)
    else:
        st.html("""
        <div class="lp-card">
            <div class="title-2" style="color: var(--casgs-text);">No live simulation run in this session yet</div>
            <p class="body-6" style="color: var(--casgs-muted); margin-top: 8px;">
                Click Launch Control Lab to select a disturbance scenario and run live ODE simulation, RLS estimation, and 3 gate verification.
            </p>
        </div>
        """)

    # FAQ SECTION (plain Q&A items, no hyphens in copy)
    st.html("""
    <section class="lp-section" id="faq">
        <div class="lp-section-header">
            <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase; margin-bottom: 8px;">Questions and Answers</div>
            <h2 class="heading-3" style="color: var(--casgs-text);">Technical scope and safety details</h2>
        </div>
    </section>
    """)

    faqs = [
        (
            "Does the Control Lab run real simulations or static mock data?",
            "The Interactive 3D Control Laboratory and AI Decision Centre run live Python ODE simulations, noise robust RLS estimation, Gaussian Process candidate scoring, and three gate Digital Twin replay on demand. The Benchmark and Validation pages display recorded results from the 216 run offline campaign.",
        ),
        (
            "What happens if the AI model is uncertain or fails a gate?",
            "The pipeline issues a HOLD decision and keeps the proven Startup PI gains active. No unverified candidate is ever written to the controller.",
        ),
        (
            "How does Gate 3 verify robustness before deployment?",
            "Gate 3 parameterizes a Digital Twin using the independently validated capacitance estimate and simulates nine stress cases covering plus or minus 15 percent capacitance uncertainty across three noise seeds.",
        ),
        (
            "How do you prevent current spikes when switching gains?",
            "Approved gains ramp smoothly through a rate limited deployment manager that aligns the PI integrator state for bumpless transfer.",
        ),
        (
            "What runtime protections stay active after a gain update?",
            "A deterministic runtime monitor watches voltage bounds (760 to 840 V soft band, 720 to 880 V hard trip band) and oscillation indicators at every 0.1 ms step, triggering immediate rollback or protective trip if limits are crossed.",
        ),
        (
            "Is CASGS RV certified for physical charger hardware?",
            "No. CASGS RV is an offline Software in the Loop research prototype built for control validation and jury demonstration, not physical hardware deployment.",
        ),
    ]

    for q, a in faqs:
        with st.expander(q):
            st.html(f'<p class="body-6" style="color: var(--casgs-muted); margin: 0;">{html.escape(a)}</p>')

    # RISK REVERSAL & FINAL CTA
    st.html("""
    <section class="lp-section">
        <div class="lp-card" style="padding: 40px;">
            <div class="caption-3" style="color: var(--casgs-primary); text-transform: uppercase; margin-bottom: 8px;">Ready to inspect the loop</div>
            <h2 class="heading-3" style="color: var(--casgs-text); max-width: 680px;">
                Test any disturbance scenario with live gate telemetry
            </h2>
            <p class="body-3" style="color: var(--casgs-muted); max-width: 680px; margin-top: 12px; margin-bottom: 8px;">
                Automatic HOLD fallback keeps baseline stability intact whenever verification gates reject a proposal.
                Explore live 3D power flow, gate audits, and fault injection inside the laboratory.
            </p>
        </div>
    </section>
    """)

    if st.button("Launch Control Lab", type="primary", key="lp_final_cta"):
        _navigate("Interactive 3D Control Laboratory")

    # 3D CHARGER INSIDE VIEW SECTION (at the end of the landing page)
    _render_3d_charger_viewer()

    # FOOTER
    st.html("""
    <footer style="margin-top: 48px; padding: 24px 0 16px 0; border-top: 1px solid var(--casgs-border); display: flex; flex-wrap: wrap; justify-content: space-between; gap: 16px;">
        <div class="caption-4" style="color: var(--casgs-muted);">
            CASGS RV
        </div>
        <div class="caption-4" style="color: var(--casgs-muted); display: flex; gap: 24px;">
            <a href="#top" style="color: var(--casgs-muted); text-decoration: none;">Back to top</a>
        </div>
    </footer>
    """)
