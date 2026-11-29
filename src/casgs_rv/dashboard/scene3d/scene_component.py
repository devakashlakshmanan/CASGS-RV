"""
Interactive 3D EV Charging & AI Control Laboratory Component (Tasks 10–13, 18–24, 44–47)
Uses locally bundled Three.js r128 + OrbitControls for 100% offline WebGL rendering,
with synchronized browser-side waveform playback and graceful 2D Canvas fallback.
"""
import json
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

ASSETS_JS_DIR = Path(__file__).resolve().parents[1] / "assets" / "js"


@st.cache_data(show_spinner=False)
def _load_three_bundle() -> tuple[str, str]:
    three_path = ASSETS_JS_DIR / "three.min.js"
    orbit_path = ASSETS_JS_DIR / "OrbitControls.js"
    three_js = three_path.read_text(encoding="utf-8") if three_path.exists() else ""
    orbit_js = orbit_path.read_text(encoding="utf-8") if orbit_path.exists() else ""
    return three_js, orbit_js


def render_3d_laboratory(
    payload: dict,
    mode: str = "plant",
    theme: str = "Light",
    height: int = 620,
    active_step: int = 1,
    auto_camera: bool = True,
    highlight_fault: str | None = None,
):
    """
    Render the interactive Three.js 3D scene with embedded component inspector,
    camera presets, synchronized waveform playback, and 2D WebGL fallback.
    """
    three_js, orbit_js = _load_three_bundle()
    payload_json = json.dumps(payload, ensure_ascii=False)
    config_json = json.dumps({
        "mode": mode,
        "theme": theme,
        "activeStep": int(active_step),
        "autoCamera": bool(auto_camera),
        "highlightFault": highlight_fault,
        "hasThree": bool(three_js and orbit_js),
    })

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: {"#F8FAFC" if theme == "Light" else "#0B1120"};
    color: {"#0F172A" if theme == "Light" else "#F8FAFC"};
    overflow: hidden;
  }}
  .lab-shell {{
    display: flex;
    flex-direction: column;
    width: 100%;
    height: {height}px;
    border: 1px solid {"#E2E8F0" if theme == "Light" else "#263449"};
    border-radius: 12px;
    overflow: hidden;
    background: {"#FFFFFF" if theme == "Light" else "#0F172A"};
  }}
  .lab-toolbar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    padding: 8px 12px;
    background: {"#F1F5F9" if theme == "Light" else "#111C2E"};
    border-bottom: 1px solid {"#E2E8F0" if theme == "Light" else "#263449"};
    font-size: 11.5px;
  }}
  .btn-group {{ display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }}
  .lab-btn {{
    padding: 4px 9px;
    border-radius: 6px;
    border: 1px solid {"#CBD5E1" if theme == "Light" else "#334155"};
    background: {"#FFFFFF" if theme == "Light" else "#1E293B"};
    color: {"#0F172A" if theme == "Light" else "#F8FAFC"};
    cursor: pointer;
    font-size: 11px;
    font-weight: 600;
    transition: all 120ms ease;
  }}
  .lab-btn:hover {{
    border-color: #0D9488;
    color: #0D9488;
  }}
  .lab-btn.active {{
    background: #0D9488;
    color: #FFFFFF;
    border-color: #0D9488;
  }}
  .lab-main {{
    position: relative;
    flex: 1;
    display: flex;
    min-height: 0;
  }}
  #viewport {{
    flex: 1;
    position: relative;
    min-width: 0;
    cursor: grab;
  }}
  #viewport:active {{ cursor: grabbing; }}
  .hud-badge {{
    position: absolute;
    top: 10px;
    left: 10px;
    padding: 6px 10px;
    border-radius: 8px;
    font-size: 11px;
    font-weight: 600;
    background: {"rgba(255,255,255,0.90)" if theme == "Light" else "rgba(15,23,42,0.88)"};
    border: 1px solid {"#E2E8F0" if theme == "Light" else "#334155"};
    pointer-events: none;
    backdrop-filter: blur(4px);
    z-index: 5;
  }}
  .legend-bar {{
    position: absolute;
    bottom: 10px;
    left: 10px;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    padding: 5px 10px;
    border-radius: 8px;
    font-size: 10.5px;
    background: {"rgba(255,255,255,0.90)" if theme == "Light" else "rgba(15,23,42,0.88)"};
    border: 1px solid {"#E2E8F0" if theme == "Light" else "#334155"};
    z-index: 5;
  }}
  .legend-item {{ display: inline-flex; align-items: center; gap: 4px; }}
  .dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
  .inspector-panel {{
    width: 280px;
    border-left: 1px solid {"#E2E8F0" if theme == "Light" else "#263449"};
    background: {"#FFFFFF" if theme == "Light" else "#111C2E"};
    padding: 12px;
    overflow-y: auto;
    font-size: 12px;
  }}
  @media (max-width: 780px) {{
    .inspector-panel {{ display: none; }}
  }}
  .insp-eyebrow {{
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
    color: #0D9488;
    text-transform: uppercase;
  }}
  .insp-title {{
    font-size: 15px;
    font-weight: 750;
    margin: 3px 0 6px 0;
  }}
  .insp-status {{
    display: inline-block;
    padding: 2px 8px;
    border-radius: 5px;
    font-size: 10.5px;
    font-weight: 700;
    margin-bottom: 8px;
  }}
  .insp-desc {{
    font-size: 11.5px;
    line-height: 1.45;
    color: {"#475569" if theme == "Light" else "#94A3B8"};
    margin-bottom: 10px;
  }}
  .insp-kv {{
    display: flex;
    justify-content: space-between;
    padding: 4px 0;
    border-bottom: 1px solid {"#F1F5F9" if theme == "Light" else "#1E293B"};
    font-size: 11.5px;
  }}
  .insp-kv b {{ font-family: "JetBrains Mono", Consolas, monospace; }}
  .playback-bar {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    padding: 7px 12px;
    background: {"#F8FAFC" if theme == "Light" else "#0B1120"};
    border-top: 1px solid {"#E2E8F0" if theme == "Light" else "#263449"};
    font-size: 11.5px;
  }}
  .scrubber {{ flex: 1; min-width: 120px; accent-color: #0D9488; }}
  #scopeCanvas {{
    width: 100%;
    height: 58px;
    display: block;
    background: {"#FFFFFF" if theme == "Light" else "#0F172A"};
    border-top: 1px solid {"#E2E8F0" if theme == "Light" else "#263449"};
  }}
  .fallback-box {{
    padding: 16px;
    height: 100%;
    overflow-y: auto;
  }}
</style>
</head>
<body>
<div class="lab-shell" id="labShell">
  <div class="lab-toolbar">
    <div class="btn-group">
      <strong style="color:#0D9488;margin-right:4px;">3D LAB</strong>
      <button class="lab-btn" onclick="setCam('iso')">Isometric</button>
      <button class="lab-btn" onclick="setCam('top')">Top View</button>
      <button class="lab-btn" onclick="setCam('reset')">Reset</button>
      <button class="lab-btn" onclick="focusTarget('dc_capacitor')">DC-Link</button>
      <button class="lab-btn" onclick="focusTarget('pi_controller')">PI Loop</button>
      <button class="lab-btn" onclick="focusTarget('ai_supervisor')">AI Gates</button>
    </div>
    <div class="btn-group">
      <span style="opacity:0.75;">Drag: Rotate • Scroll: Zoom • Click: Inspect</span>
      <button class="lab-btn" onclick="toggleFullscreen()">⛶ Fullscreen</button>
    </div>
  </div>

  <div class="lab-main">
    <div id="viewport">
      <div class="hud-badge" id="hudBadge">Conceptual Averaged Model (Not Switching-Level)</div>
      <div class="legend-bar">
        <span class="legend-item"><span class="dot" style="background:#0D9488"></span>Power Flow (Illustrative)</span>
        <span class="legend-item"><span class="dot" style="background:#0284C7"></span>Sensor Feedback</span>
        <span class="legend-item"><span class="dot" style="background:#7C3AED"></span>AI Info</span>
        <span class="legend-item"><span class="dot" style="background:#059669"></span>Verified Gain Update</span>
      </div>
    </div>
    <div class="inspector-panel" id="inspectorPanel">
      <div class="insp-eyebrow">Component Inspector</div>
      <div class="insp-title" id="inspTitle">Click any 3D module</div>
      <div class="insp-status" id="inspStatus" style="background:rgba(13,148,136,0.12);color:#0D9488;">READY</div>
      <div class="insp-desc" id="inspDesc">
        Select any block in the 3D EV charging laboratory to inspect its role, beginner explanation, and live telemetry.
      </div>
      <div id="inspMetrics"></div>
    </div>
  </div>

  <canvas id="scopeCanvas"></canvas>

  <div class="playback-bar" id="playbackBar">
    <button class="lab-btn active" id="playBtn" onclick="togglePlay()">▶ Play</button>
    <button class="lab-btn" onclick="restartPlay()">↺ Restart</button>
    <button class="lab-btn" onclick="stepFrame(-1)">◀</button>
    <button class="lab-btn" onclick="stepFrame(1)">▶</button>
    <input type="range" id="scrubber" class="scrubber" min="0" max="1" value="0" oninput="scrubTo(this.value)" />
    <span id="timeLabel" style="font-family:monospace;font-weight:700;">t = 0.000 s</span>
    <select id="speedSel" class="lab-btn" onchange="setSpeed(this.value)">
      <option value="0.25">0.25x</option>
      <option value="0.5">0.5x</option>
      <option value="1" selected>1.0x</option>
      <option value="2">2.0x</option>
    </select>
    <span id="liveReadout" style="font-family:monospace;font-size:11px;">V: 800.0 V | I: 0.0 A</span>
  </div>
</div>

<script>
{three_js}
</script>
<script>
{orbit_js}
</script>
<script>
const PAYLOAD = {payload_json};
const CFG = {config_json};
const IS_DARK = CFG.theme === "Dark";

const playback = PAYLOAD.playback || {{ count: 0, time: [] }};
const specs = PAYLOAD.specs || {{ v_ref_v: 800, c_nominal_f: 0.002, p_rated_w: 30000, i_max_a: 45, startup_kp: 1.763, startup_ki: 114.5 }};
const approval = PAYLOAD.approval || {{ decision: "NONE" }};
const scen = PAYLOAD.scenario || {{}};
const stages = PAYLOAD.stages || [];

let frameIdx = 0;
let isPlaying = false;
let playSpeed = 1.0;
let lastAnimTs = 0;
let animId = null;
let selectedId = "dc_capacitor";

// Component metadata dictionary (ground-truth C vs AI C_hat kept strictly separate)
function getComponentInfo(id) {{
  const hasSim = playback.count > 0;
  const v = hasSim ? Number(playback.voltage[frameIdx] || 800) : 800.0;
  const i = hasSim ? Number(playback.current[frameIdx] || 0) : 0.0;
  const ld = hasSim ? Number(playback.load_kw[frameIdx] || 15) : (Number(scen.initial_load || 15000)/1000);
  const gr = hasSim ? Number(playback.grid_pu[frameIdx] || 1.0) : Number(scen.grid_sag_pu || 1.0);
  const kp = hasSim ? Number(playback.kp[frameIdx] || specs.startup_kp) : specs.startup_kp;
  const ki = hasSim ? Number(playback.ki[frameIdx] || specs.startup_ki) : specs.startup_ki;
  const estC = approval.estimated_capacitance_f != null ? (approval.estimated_capacitance_f * 1000).toFixed(3) + " mF" : "Unavailable";
  const actualC = scen.capacitance != null ? (scen.capacitance * 1000).toFixed(2) + " mF" : "2.00 mF";

  const map = {{
    ac_grid: {{
      title: "AC Grid Supply",
      status: gr < 0.95 ? "GRID SAG ACTIVE" : "NOMINAL",
      color: gr < 0.95 ? "#D97706" : "#059669",
      desc: "Supplies three-phase AC power to the EV charger rectifier. Grid voltage dips reduce available headroom.",
      kv: [["Grid Voltage", gr.toFixed(3) + " p.u."], ["Rated Power", (specs.p_rated_w/1000).toFixed(0) + " kW"]]
    }},
    converter: {{
      title: "Power Conversion Stage",
      status: playback.tripped ? "TRIPPED" : "REGULATING",
      color: playback.tripped ? "#DC2626" : "#059669",
      desc: "Conceptual averaged AC-DC power stage that tracks the PI controller current reference I*.",
      kv: [["Converter Current", i.toFixed(2) + " A"], ["Current Limit", "±" + specs.i_max_a + " A"], ["Time Constant", "1.0 ms"]]
    }},
    dc_capacitor: {{
      title: "DC-Link Capacitor Bank",
      status: (v < 760 || v > 840) ? "SOFT LIMIT EXCURSION" : "WITHIN 760–840 V",
      color: (v < 720 || v > 880) ? "#DC2626" : ((v < 760 || v > 840) ? "#D97706" : "#059669"),
      desc: "Energy-buffering capacitor bank that smooths DC voltage during sudden charging load or grid changes.",
      kv: [["DC-Link Voltage", v.toFixed(2) + " V"], ["Reference V_dc", specs.v_ref_v + " V"], ["Nominal C0", "2.00 mF"], ["Scenario C (Sim)", actualC], ["RLS C_hat (AI)", estC]]
    }},
    voltage_sensor: {{
      title: "DC-Link Voltage Sensor",
      status: Number(scen.noise_std || 0) > 1.0 ? "HIGH NOISE" : "HEALTHY",
      color: Number(scen.noise_std || 0) > 1.0 ? "#D97706" : "#0284C7",
      desc: "Measures DC-link voltage for the PI loop and supervisory RLS estimation.",
      kv: [["Measured V_dc", (hasSim ? Number(playback.measured_voltage[frameIdx] || v) : v).toFixed(2) + " V"], ["Noise Std", Number(scen.noise_std || 0.2).toFixed(2) + " V"], ["Delay", (Number(scen.sensor_delay || 0)*1000).toFixed(2) + " ms"]]
    }},
    current_sensor: {{
      title: "Converter Current Sensor",
      status: Math.abs(i) >= specs.i_max_a * 0.98 ? "AT LIMIT" : "NOMINAL",
      color: Math.abs(i) >= specs.i_max_a * 0.98 ? "#D97706" : "#0284C7",
      desc: "Monitors converter output current against the ±45 A protection limit.",
      kv: [["Current I", i.toFixed(2) + " A"], ["Limit", "±45.0 A"]]
    }},
    pi_controller: {{
      title: "Deterministic PI Controller",
      status: "FAST LOOP (0.1 ms)",
      color: "#0D9488",
      desc: "Continuously regulates DC-link voltage at 800 V independently of the AI. Only accepts verified bumpless gain updates.",
      kv: [["Active Kp", kp.toFixed(4)], ["Active Ki", ki.toFixed(2)], ["Error (V_ref-V)", (specs.v_ref_v - v).toFixed(2) + " V"]]
    }},
    ev_load: {{
      title: "EV Charging Load",
      status: "ACTIVE DEMAND",
      color: "#0D9488",
      desc: "Represents the electric vehicle battery charging demand drawing power from the 800 V DC-link.",
      kv: [["Load Demand", ld.toFixed(2) + " kW"], ["Max Rating", "30.0 kW"]]
    }},
    ai_supervisor: {{
      title: "AI Supervisory & 3-Gate Stack",
      status: approval.decision || "READY",
      color: approval.decision === "APPROVE" ? "#059669" : (approval.decision === "HOLD" ? "#D97706" : "#7C3AED"),
      desc: "Offline supervisory layer: GP proposes gains, and Gates 1–3 verify safety before deployment. Never drives switching directly.",
      kv: [["AI Decision", approval.decision || "Not Run"], ["Stage", approval.stage || "N/A"], ["Approved Kp", approval.approved_kp != null ? Number(approval.approved_kp).toFixed(4) : "Retained"]]
    }},
  }};
  return map[id] || map.dc_capacitor;
}}

function updateInspector(id) {{
  selectedId = id;
  const info = getComponentInfo(id);
  document.getElementById("inspTitle").textContent = info.title;
  const stEl = document.getElementById("inspStatus");
  stEl.textContent = info.status;
  stEl.style.color = info.color;
  stEl.style.background = info.color + "1F";
  document.getElementById("inspDesc").textContent = info.desc;
  const kvHtml = info.kv.map(([k, val]) => `<div class="insp-kv"><span>${{k}}</span><b>${{val}}</b></div>`).join("");
  document.getElementById("inspMetrics").innerHTML = kvHtml;
}}

// Synchronized scope canvas
function drawScope() {{
  const canvas = document.getElementById("scopeCanvas");
  const ctx = canvas.getContext("2d");
  canvas.width = canvas.clientWidth;
  canvas.height = canvas.clientHeight;
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);

  if (!playback.count) {{
    ctx.fillStyle = IS_DARK ? "#64748B" : "#94A3B8";
    ctx.font = "11px Inter, sans-serif";
    ctx.fillText("Run a simulation to enable synchronized waveform playback.", 14, h/2 + 4);
    return;
  }}

  // Map voltage [700, 900] -> [h-4, 4]
  const yOf = (v) => h - 4 - ((Math.max(700, Math.min(900, v)) - 700) / 200) * (h - 8);
  // Soft band 760-840
  ctx.fillStyle = "rgba(13, 148, 136, 0.08)";
  ctx.fillRect(0, yOf(840), w, yOf(760) - yOf(840));
  // 800V ref line
  ctx.strokeStyle = IS_DARK ? "#334155" : "#CBD5E1";
  ctx.setLineDash([4, 4]);
  ctx.beginPath(); ctx.moveTo(0, yOf(800)); ctx.lineTo(w, yOf(800)); ctx.stroke();
  ctx.setLineDash([]);

  const n = playback.count;
  // Baseline trace
  ctx.strokeStyle = "#94A3B8";
  ctx.lineWidth = 1.2;
  ctx.beginPath();
  for (let i = 0; i < n; i++) {{
    const x = (i / Math.max(1, n - 1)) * w;
    const y = yOf(playback.baseline_voltage[i]);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }}
  ctx.stroke();

  // CASGS-RV trace
  ctx.strokeStyle = playback.tripped ? "#DC2626" : "#0D9488";
  ctx.lineWidth = 2.0;
  ctx.beginPath();
  for (let i = 0; i < n; i++) {{
    const x = (i / Math.max(1, n - 1)) * w;
    const y = yOf(playback.voltage[i]);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }}
  ctx.stroke();

  // Cursor
  const cx = (frameIdx / Math.max(1, n - 1)) * w;
  ctx.strokeStyle = "#D97706";
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(cx, 0); ctx.lineTo(cx, h); ctx.stroke();
}}

function syncPlaybackUI() {{
  const bar = document.getElementById("playbackBar");
  const scrubber = document.getElementById("scrubber");
  if (!playback.count) {{
    scrubber.disabled = true;
    document.getElementById("timeLabel").textContent = "No Simulation";
    document.getElementById("liveReadout").textContent = "V: 800.0 V | I: 0.0 A";
    drawScope();
    updateInspector(selectedId);
    return;
  }}
  scrubber.disabled = false;
  scrubber.max = playback.count - 1;
  scrubber.value = frameIdx;
  const t = Number(playback.time[frameIdx] || 0);
  const v = Number(playback.voltage[frameIdx] || 800);
  const c = Number(playback.current[frameIdx] || 0);
  const suffix = (playback.tripped && frameIdx === playback.count - 1) ? " [TRIPPED]" : "";
  document.getElementById("timeLabel").textContent = `t = ${{t.toFixed(4)}} s${{suffix}}`;
  document.getElementById("liveReadout").textContent = `V: ${{v.toFixed(1)}} V | I: ${{c.toFixed(1)}} A`;
  drawScope();
  updateInspector(selectedId);
}}

function togglePlay() {{
  if (!playback.count) return;
  isPlaying = !isPlaying;
  document.getElementById("playBtn").textContent = isPlaying ? "⏸ Pause" : "▶ Play";
  if (isPlaying && frameIdx >= playback.count - 1) frameIdx = 0;
}}
function restartPlay() {{
  frameIdx = 0;
  syncPlaybackUI();
}}
function stepFrame(delta) {{
  if (!playback.count) return;
  isPlaying = false;
  document.getElementById("playBtn").textContent = "▶ Play";
  frameIdx = Math.max(0, Math.min(playback.count - 1, frameIdx + delta));
  syncPlaybackUI();
}}
function scrubTo(val) {{
  frameIdx = Number(val);
  syncPlaybackUI();
}}
function setSpeed(val) {{ playSpeed = Number(val); }}
function toggleFullscreen() {{
  const el = document.getElementById("labShell");
  if (!document.fullscreenElement) el.requestFullscreen?.();
  else document.exitFullscreen?.();
}}

// Initialize Three.js WebGL with graceful 2D Canvas fallback
let scene, camera, renderer, controls;
const moduleMeshes = {{}};
const flowParticles = [];
let raycaster, mouse;

function makeLabelSprite(text, bgColor, textColor) {{
  const c = document.createElement("canvas");
  c.width = 256; c.height = 64;
  const ctx = c.getContext("2d");
  ctx.fillStyle = bgColor;
  ctx.beginPath();
  ctx.roundRect ? ctx.roundRect(4, 8, 248, 48, 10) : ctx.fillRect(4, 8, 248, 48);
  ctx.fill();
  ctx.strokeStyle = "#0D9488";
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.fillStyle = textColor;
  ctx.font = "bold 20px Inter, sans-serif";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(text, 128, 32);
  const tex = new THREE.CanvasTexture(c);
  const mat = new THREE.SpriteMaterial({{ map: tex, transparent: true }});
  const sp = new THREE.Sprite(mat);
  sp.scale.set(2.4, 0.6, 1);
  return sp;
}}

function addModuleBox(id, label, x, y, z, w, h, d, colorHex) {{
  const geo = new THREE.BoxGeometry(w, h, d);
  const mat = new THREE.MeshStandardMaterial({{ color: colorHex, roughness: 0.35, metalness: 0.25 }});
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.set(x, y, z);
  mesh.userData = {{ id, baseColor: colorHex }};
  scene.add(mesh);
  moduleMeshes[id] = mesh;

  const lbl = makeLabelSprite(label, IS_DARK ? "#111C2E" : "#FFFFFF", IS_DARK ? "#F8FAFC" : "#0F172A");
  lbl.position.set(x, y + h/2 + 0.55, z);
  scene.add(lbl);
  return mesh;
}}

function addFlowTrack(p1, p2, colorHex, kind, count=4) {{
  const curve = new THREE.LineCurve3(new THREE.Vector3(...p1), new THREE.Vector3(...p2));
  const lineGeo = new THREE.BufferGeometry().setFromPoints([curve.v1, curve.v2]);
  const lineMat = new THREE.LineBasicMaterial({{ color: colorHex, transparent: true, opacity: 0.45 }});
  scene.add(new THREE.Line(lineGeo, lineMat));

  const pGeo = new THREE.SphereGeometry(0.10, 10, 10);
  const pMat = new THREE.MeshBasicMaterial({{ color: colorHex }});
  for (let i = 0; i < count; i++) {{
    const p = new THREE.Mesh(pGeo, pMat);
    scene.add(p);
    flowParticles.push({{ mesh: p, curve, t: i / count, kind }});
  }}
}}

function setCam(preset) {{
  if (!camera || !controls) return;
  if (preset === "iso" || preset === "reset") {{
    camera.position.set(0, 7.5, 12.5);
    controls.target.set(0, 0.8, 0);
  }} else if (preset === "top") {{
    camera.position.set(0, 15, 0.1);
    controls.target.set(0, 0, 0);
  }}
  controls.update();
}}

function focusTarget(id) {{
  const m = moduleMeshes[id];
  if (!m || !camera || !controls) return;
  controls.target.copy(m.position);
  camera.position.set(m.position.x + 2.5, m.position.y + 3.2, m.position.z + 5.0);
  controls.update();
  updateInspector(id);
}}

function init3D() {{
  const vp = document.getElementById("viewport");
  if (!CFG.hasThree || typeof THREE === "undefined") {{
    throw new Error("Three.js bundle unavailable");
  }}
  renderer = new THREE.WebGLRenderer({{ antialias: true, powerPreference: "high-performance" }});
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(vp.clientWidth, vp.clientHeight);
  vp.appendChild(renderer.domElement);

  scene = new THREE.Scene();
  scene.background = new THREE.Color(IS_DARK ? 0x0B1120 : 0xF1F5F9);

  camera = new THREE.PerspectiveCamera(45, vp.clientWidth / Math.max(1, vp.clientHeight), 0.1, 100);
  controls = new THREE.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  setCam("iso");

  scene.add(new THREE.AmbientLight(0xffffff, IS_DARK ? 0.7 : 0.85));
  const dir = new THREE.DirectionalLight(0xffffff, 0.8);
  dir.position.set(8, 14, 10);
  scene.add(dir);

  const grid = new THREE.GridHelper(22, 22, 0x0D9488, IS_DARK ? 0x1E293B : 0xCBD5E1);
  grid.position.y = -0.01;
  scene.add(grid);

  if (CFG.mode === "workflow") {{
    // 12-stage 3D supervisory architecture
    const tierSep = new THREE.Mesh(
      new THREE.PlaneGeometry(16, 4.5),
      new THREE.MeshBasicMaterial({{ color: 0x0D9488, transparent: true, opacity: 0.08, side: THREE.DoubleSide }})
    );
    tierSep.rotation.x = -Math.PI / 2;
    tierSep.position.set(0, 1.8, -0.5);
    scene.add(tierSep);

    const coords = [
      [-6, 0.6, 2.2], [-3, 0.6, 2.2], [0, 0.6, 2.2], [3, 0.6, 2.2],
      [-5.5, 2.6, -1.2], [-3.3, 2.6, -1.2], [-1.1, 2.6, -1.2], [1.1, 2.6, -1.2],
      [3.3, 2.6, -1.2], [5.5, 2.6, -1.2], [5.5, 0.6, 2.2], [0, 0.6, 4.2]
    ];
    const colorMap = {{ approved: 0x059669, hold: 0xD97706, reject: 0xDC2626, ineligible: 0x64748B }};
    stages.forEach((st, idx) => {{
      const [x, y, z] = coords[idx] || [0, 1, 0];
      const col = colorMap[st.status_slug] || 0x0D9488;
      const m = addModuleBox("step_" + st.step, `${{st.step}}. ${{st.title.slice(0,18)}}`, x, y, z, 1.6, 0.85, 1.1, col);
      if (st.step === CFG.activeStep) {{
        m.scale.set(1.22, 1.22, 1.22);
        if (CFG.autoCamera) {{
          controls.target.set(x, y, z);
          camera.position.set(x + 2.2, y + 3.0, z + 5.2);
          controls.update();
        }}
      }}
      if (idx > 0) {{
        const [px, py, pz] = coords[idx - 1];
        addFlowTrack([px, py, pz], [x, y, z], 0x0D9488, "power", 2);
      }}
    }});
  }} else {{
    // Physical EV Charging & Supervisory Control Laboratory
    addModuleBox("ac_grid", "AC Grid Supply", -6.5, 0.8, 0, 1.6, 1.6, 1.6, 0x475569);
    addModuleBox("converter", "30 kW Converter", -3.4, 0.75, 0, 1.8, 1.5, 1.6, 0x0284C7);
    addModuleBox("dc_capacitor", "DC-Link (2 mF)", 0.0, 0.85, 0, 1.5, 1.7, 1.5, 0x0D9488);
    addModuleBox("voltage_sensor", "V_dc Sensor", 0.0, 0.45, 2.2, 0.9, 0.7, 0.9, 0x38BDF8);
    addModuleBox("current_sensor", "I Sensor", -1.7, 0.45, 2.2, 0.9, 0.7, 0.9, 0x38BDF8);
    addModuleBox("pi_controller", "Deterministic PI", -3.4, 0.6, 2.8, 1.7, 1.1, 1.2, 0x0D9488);
    addModuleBox("ev_load", "EV Charging Load", 4.2, 0.7, 0, 2.6, 1.3, 1.6, 0x0F766E);
    addModuleBox("ai_supervisor", "AI & 3-Gate Stack", -0.8, 2.8, -2.5, 3.6, 1.3, 1.5, 0x6366F1);

    // Power, Feedback, AI, and Gain Deployment Flows
    addFlowTrack([-5.6, 0.8, 0], [-4.3, 0.8, 0], 0x0D9488, "power", 4);
    addFlowTrack([-2.5, 0.8, 0], [-0.8, 0.8, 0], 0x0D9488, "power", 4);
    addFlowTrack([0.8, 0.8, 0], [2.9, 0.8, 0], 0x0D9488, "power", 4);
    addFlowTrack([0, 0.5, 1.7], [-2.5, 0.5, 2.6], 0x0284C7, "feedback", 3);
    addFlowTrack([-3.4, 0.6, 2.1], [-3.4, 0.6, 0.9], 0x0284C7, "feedback", 3);
    addFlowTrack([0, 0.8, 1.8], [-0.8, 2.2, -2.0], 0x7C3AED, "ai", 3);
    addFlowTrack([-0.8, 2.2, -2.0], [-3.4, 1.1, 2.8], 0x059669, "gain_deploy", 3);
  }}

  raycaster = new THREE.Raycaster();
  mouse = new THREE.Vector2();
  renderer.domElement.addEventListener("pointerdown", (e) => {{
    const rect = renderer.domElement.getBoundingClientRect();
    mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    raycaster.setFromCamera(mouse, camera);
    const hits = raycaster.intersectObjects(Object.values(moduleMeshes));
    if (hits.length > 0) {{
      const id = hits[0].object.userData.id;
      if (!id.startsWith("step_")) updateInspector(id);
    }}
  }});

  window.addEventListener("resize", () => {{
    if (!renderer || !camera) return;
    renderer.setSize(vp.clientWidth, vp.clientHeight);
    camera.aspect = vp.clientWidth / Math.max(1, vp.clientHeight);
    camera.updateProjectionMatrix();
  }});

  function animate(ts) {{
    animId = requestAnimationFrame(animate);
    const dt = lastAnimTs ? (ts - lastAnimTs) / 1000 : 0.016;
    lastAnimTs = ts;

    if (isPlaying && playback.count > 1) {{
      frameIdx = Math.min(playback.count - 1, frameIdx + Math.max(1, Math.round(dt * 30 * playSpeed)));
      syncPlaybackUI();
      if (frameIdx >= playback.count - 1) {{
        isPlaying = false;
        document.getElementById("playBtn").textContent = "▶ Play";
      }}
    }}

    const approveDeploy = (approval.decision === "APPROVE" && Number(PAYLOAD.gain_updates || 0) > 0);
    const curLoad = playback.count ? Number(playback.load_kw[frameIdx] || 15) : 15;
    const flowRate = playback.tripped ? 0.0 : Math.max(0.2, Math.min(1.6, curLoad / 20.0));

    for (const fp of flowParticles) {{
      if (fp.kind === "gain_deploy" && !approveDeploy) {{
        fp.mesh.visible = false;
        continue;
      }}
      fp.mesh.visible = true;
      const spd = fp.kind === "power" ? flowRate * 0.65 : 0.45;
      fp.t = (fp.t + dt * spd) % 1.0;
      fp.mesh.position.copy(fp.curve.getPoint(fp.t));
    }}

    if (moduleMeshes.dc_capacitor && playback.count) {{
      const v = Number(playback.voltage[frameIdx] || 800);
      const col = (v < 720 || v > 880) ? 0xDC2626 : ((v < 760 || v > 840) ? 0xD97706 : 0x0D9488);
      moduleMeshes.dc_capacitor.material.color.setHex(col);
    }}
    if (CFG.highlightFault && moduleMeshes[CFG.highlightFault]) {{
      moduleMeshes[CFG.highlightFault].material.color.setHex(0xDC2626);
    }}

    controls.update();
    renderer.render(scene, camera);
  }}
  animate(0);
}}

try {{
  init3D();
}} catch (err) {{
  const vp = document.getElementById("viewport");
  vp.innerHTML = `<div class="fallback-box">
    <h4 style="color:#D97706;margin-bottom:8px;">⚠️ WebGL 3D Unavailable — 2D Fallback Active</h4>
    <p style="font-size:12px;margin-bottom:10px;">Your browser or environment does not support WebGL (${{err.message}}). All simulation controls, AI decisions, and waveform playback remain fully operational.</p>
    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px;">
      <div class="lab-btn" onclick="updateInspector('ac_grid')">⚡ AC Grid Supply</div>
      <div class="lab-btn" onclick="updateInspector('converter')">🔌 30 kW Converter</div>
      <div class="lab-btn" onclick="updateInspector('dc_capacitor')">🔋 DC-Link (2 mF)</div>
      <div class="lab-btn" onclick="updateInspector('pi_controller')">🎛️ Deterministic PI</div>
      <div class="lab-btn" onclick="updateInspector('ai_supervisor')">🧠 AI & 3-Gate Stack</div>
      <div class="lab-btn" onclick="updateInspector('ev_load')">🚗 EV Charging Load</div>
    </div>
  </div>`;
}}

syncPlaybackUI();

window.addEventListener("beforeunload", () => {{
  if (animId) cancelAnimationFrame(animId);
  if (renderer) renderer.dispose();
}});
</script>
</body>
</html>"""

    components.html(html_doc, height=height + 10, scrolling=False)
