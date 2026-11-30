import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { CSS2DRenderer, CSS2DObject } from "three/examples/jsm/renderers/CSS2DRenderer.js";
import { PART_META } from "./partRoles.js";
import { createSharedMaterials } from "./materials.js";
import { buildInternals } from "./internals.js";
import { buildExteriorAndEV } from "./exterior.js";
import { integratePlantRK4 } from "./rk4Fallback.js";
import PARTS_CONTENT from "../parts_content.json";

const COLORS = {
  primary: "#15803D",
  hold: "#D97706",
  trip: "#DC2626",
};

const CAT_COLOR = {
  Power: "#15803D",
  "Energy storage": "#C77D3A",
  Protection: "#1E3A5F",
  Cooling: "#64748B",
  "Control & sensing": "#0891B2",
  External: "#94A3B8",
  Software: "#0891B2",
};

const CAM_PRESETS = {
  home: { pos: [3.2, 2.2, 5.2], target: [0.3, 0.9, 0] },
  front: { pos: [0.0, 1.3, 4.8], target: [0.0, 1.0, 0] },
  side: { pos: [5.2, 1.4, 0.2], target: [0.2, 1.0, 0] },
  top: { pos: [0.2, 6.8, 0.4], target: [0.2, 0.6, 0] },
  inside: { pos: [0.65, 1.35, 2.05], target: [0.0, 0.98, 0.04] },
  power: { pos: [0.2, 2.4, 5.6], target: [0.2, 0.75, 0] },
};

function hasWebGL() {
  try {
    const c = document.createElement("canvas");
    return !!(window.WebGLRenderingContext && (c.getContext("webgl") || c.getContext("experimental-webgl")));
  } catch {
    return false;
  }
}

function injectStyles() {
  if (document.getElementById("casgs-inside-v2")) return;
  const s = document.createElement("style");
  s.id = "casgs-inside-v2";
  s.textContent = `
    .cv-shell { background:#FFFFFF; color:#0B2B1A; border:1px solid #D3EBDD; border-radius:10px; font-family:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; overflow:hidden; display:flex; flex-direction:column; }
    .cv-topbar { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px; padding:8px 12px; background:#EAF7EF; border-bottom:1px solid #D3EBDD; font-size:12px; }
    .cv-mono { font-family:"JetBrains Mono",ui-monospace,Consolas,monospace; }
    .cv-badge { display:inline-flex; align-items:center; gap:6px; padding:3px 8px; border-radius:5px; border:1px solid #D3EBDD; background:#FFFFFF; font-size:11px; font-weight:600; }
    .cv-main { display:grid; grid-template-columns:minmax(0,1fr) 330px; min-height:540px; width:100%; box-sizing:border-box; }
    .cv-main.collapsed { grid-template-columns:minmax(0,1fr) 0px; }
    .cv-viewport { position:relative; background:linear-gradient(180deg,#FFFFFF 0%,#EAF7EF 100%); min-height:540px; overflow:hidden; }
    .cv-tooltip { position:absolute; pointer-events:none; background:rgba(255,255,255,0.96); border:1px solid #15803D; color:#0B2B1A; padding:6px 9px; border-radius:6px; font-size:11.5px; display:none; z-index:12; box-shadow:0 4px 12px rgba(11,43,26,0.1); }
    .cv-tour-cap { position:absolute; bottom:12px; left:12px; background:rgba(255,255,255,0.95); border:1px solid #15803D; padding:6px 10px; border-radius:6px; font-size:12px; font-weight:600; display:none; z-index:10; }
    .cv-pin { pointer-events:auto; cursor:pointer; display:flex; flex-direction:column; align-items:center; transition:opacity 180ms ease; }
    .cv-pin-pill { display:inline-flex; align-items:center; gap:5px; background:rgba(255,255,255,0.95); border:1px solid #D3EBDD; border-radius:999px; padding:2px 7px 2px 3px; box-shadow:0 2px 6px rgba(11,43,26,0.12); white-space:nowrap; }
    .cv-pin-num { width:18px; height:18px; border-radius:50%; color:#FFFFFF; font-size:10px; font-weight:700; display:inline-flex; align-items:center; justify-content:center; }
    .cv-pin-name { font-size:10.5px; font-weight:600; color:#0B2B1A; }
    .cv-pin-line { width:1px; height:12px; background:#7F9C8B; }
    .cv-sidebar { border-left:1px solid #D3EBDD; background:#F6FBF7; display:flex; flex-direction:column; max-height:560px; overflow:hidden; }
    .cv-panel-head { padding:10px 12px; background:#FFFFFF; border-bottom:1px solid #D3EBDD; display:flex; align-items:center; justify-content:space-between; gap:6px; }
    .cv-panel-body { padding:10px 12px; overflow-y:auto; flex:1; font-size:12px; display:flex; flex-direction:column; gap:10px; }
    .cv-sec-lbl { font-family:"JetBrains Mono",monospace; font-size:10px; font-weight:700; letter-spacing:0.08em; color:#4B6B58; text-transform:uppercase; margin-bottom:2px; }
    .cv-chip { display:inline-flex; align-items:center; gap:4px; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:600; border:1px solid #D3EBDD; background:#FFFFFF; color:#0B2B1A; cursor:pointer; }
    .cv-chip:hover { border-color:#15803D; color:#15803D; background:#DCFCE7; }
    .cv-search { width:100%; box-sizing:border-box; padding:6px 8px; border:1px solid #D3EBDD; border-radius:6px; font-size:12px; background:#FFFFFF; color:#0B2B1A; }
    .cv-list-item { text-align:left; width:100%; background:#FFFFFF; border:1px solid #D3EBDD; border-radius:6px; padding:5px 8px; font-size:11.5px; cursor:pointer; display:flex; align-items:center; gap:7px; color:#0B2B1A; }
    .cv-list-item:hover, .cv-list-item.active { background:#DCFCE7; border-color:#15803D; }
    .cv-controls { display:flex; flex-wrap:wrap; align-items:center; gap:6px; padding:8px 12px; background:#FFFFFF; border-top:1px solid #D3EBDD; font-size:11.5px; }
    .cv-btn { background:#FFFFFF; color:#0B2B1A; border:1px solid #D3EBDD; border-radius:5px; padding:4px 9px; font-size:11.5px; font-weight:600; cursor:pointer; }
    .cv-btn.primary { background:#15803D; color:#FFFFFF; border-color:#15803D; }
    .cv-btn[aria-pressed="true"] { background:#DCFCE7; border-color:#15803D; color:#15803D; }
    .cv-slider { accent-color:#15803D; }
    @media (max-width:860px) {
      .cv-main { grid-template-columns:1fr; }
      .cv-viewport { min-height:340px; }
      .cv-sidebar { border-left:none; border-top:1px solid #D3EBDD; max-height:360px; }
    }
  `;
  document.head.appendChild(s);
}

const byNum = new Map(PARTS_CONTENT.map((p) => [p.num, p]));

const state = {
  container: null,
  data: null,
  scenariosMap: null,
  insideMode: false,
  explodeT: 0,
  xray: false,
  autoOrbit: false,
  labelMode: "all", // all | selected | off
  playing: !(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches),
  simProgress: 0,
  tourActive: false,
  tourIdx: 0,
  tourTimer: 0,
  selectedNum: null,
  hoveredNode: null,
  parts: new Map(),
  pins: [],
  disposeFn: null,
};

let camTweenFn = null;
let cameraRef = null;
let controlsRef = null;

function applyExplode(t) {
  state.explodeT = Math.max(0, Math.min(1, t));
  state.parts.forEach((p) => {
    p.obj.position.copy(p.restPos).addScaledVector(p.dir, p.dist * state.explodeT);
  });
}

function applySelectionDimming(selectedNode) {
  state.parts.forEach((p, name) => {
    const isSel = !selectedNode || name === selectedNode;
    p.obj.traverse((child) => {
      if (child.isMesh && child.material && !child.userData.noDim) {
        if (!["CHG_Shell", "CHG_Door", "CHG_SidePanel"].includes(name)) {
          child.material.transparent = !isSel;
          child.material.opacity = isSel ? 1.0 : 0.35;
        }
      }
    });
  });
}

export function explode(t) {
  const sl = state.container && state.container.querySelector("#cvExplodeSlider");
  const val = Math.max(0, Math.min(1, Number(t) || 0));
  if (sl) sl.value = String(Math.round(val * 100));
  applyExplode(val);
}

export function setScenario(data) {
  const d = data ? { ...data } : {};
  if (!d.waveforms || !d.waveforms.vdc || !d.waveforms.vdc.length) {
    d.waveforms = integratePlantRK4();
  }
  state.data = d;
  state.simProgress = 0;
  const app = d.approval || {};
  const dec = String(app.decision || "HOLD").toUpperCase();
  const decEl = state.container && state.container.querySelector("#cvDecision");
  const reasonEl = state.container && state.container.querySelector("#cvReason");
  if (decEl) {
    decEl.textContent = dec === "APPROVE" ? "✓ APPROVE" : "⏸ HOLD";
    decEl.style.color = dec === "APPROVE" ? "#15803D" : "#D97706";
  }
  if (reasonEl) reasonEl.textContent = app.reason || "";
}

function getLiveValues() {
  const d = state.data || {};
  const wf = d.waveforms || {};
  const vArr = wf.vdc || [800];
  const iArr = wf.current || [0];
  const lArr = wf.load_kw || [15];
  const gArr = wf.grid_pu || [1.0];
  const idx = Math.min(vArr.length - 1, Math.floor(state.simProgress * (vArr.length - 1)));
  const vdc = vArr[idx] ?? 800;
  const current = iArr[idx] ?? 0;
  const loadKw = lArr[idx] ?? 15;
  const gridPu = gArr[idx] ?? 1.0;
  const app = d.approval || {};
  const kp = app.approved_kp ?? app.active_kp ?? 1.76;
  const ki = app.approved_ki ?? app.active_ki ?? 114.5;
  const scen = d.scenario || {};
  const err = 800 - vdc;
  const tripped = Boolean(wf.tripped);
  return { vArr, iArr, idx, vdc, current, loadKw, gridPu, kp, ki, scen, app, err, tripped };
}

function liveTextForPart(num, lv) {
  switch (num) {
    case 1:
    case 2:
      return `Grid: ${lv.gridPu.toFixed(2)} pu`;
    case 3:
      return "State: CLOSED";
    case 4:
      return `State: ${lv.tripped ? "OPEN (TRIP)" : "CLOSED"}`;
    case 6:
      return `I_in: ${lv.current.toFixed(1)} A | P: ${(lv.vdc * lv.current / 1000).toFixed(1)} kW`;
    case 7:
      return `Vdc: ${lv.vdc.toFixed(1)} V (${lv.vdc < 720 || lv.vdc > 880 ? "HARD TRIP" : lv.vdc < 760 || lv.vdc > 840 ? "SOFT BAND" : "NOMINAL"})`;
    case 8:
      return `|Current|: ${Math.abs(lv.current).toFixed(1)} A (limit ±45 A)`;
    case 9:
    case 22:
      return `Load: ${lv.loadKw.toFixed(1)} kW`;
    case 11:
      return `Output: ${lv.tripped ? "OPEN" : "CLOSED"}`;
    case 12:
      return `Current: ${lv.current.toFixed(1)} A`;
    case 14:
      return `Fan speed: ${Math.min(100, Math.round(20 + (Math.abs(lv.current) / 45) * 80))}%`;
    case 15:
      return `Measured Vdc: ${lv.vdc.toFixed(1)} V | noise: ${(lv.scen.noise_std ?? 0.2).toFixed(2)} V | delay: ${((lv.scen.sensor_delay ?? 0) * 1000).toFixed(1)} ms`;
    case 16:
      return `e: ${lv.err.toFixed(1)} V | Kp: ${Number(lv.kp).toFixed(2)} | Ki: ${Number(lv.ki).toFixed(1)}`;
    case 17:
      return "Signal: ACTIVE (0.1 ms)";
    case 18:
    case 20:
      return `Status: ${lv.app.decision || "HOLD"}`;
    case 19:
      return "E-Stop: Not pressed";
    case 21:
      return `Connected: ${lv.loadKw > 0.5 ? "yes" : "no"}`;
    case 23:
      return `${lv.app.decision || "HOLD"} — ${lv.app.reason || ""}`;
    default:
      return lv.live || "";
  }
}

function renderSidePanel() {
  const body = state.container && state.container.querySelector("#cvPanelBody");
  if (!body) return;
  const lv = getLiveValues();
  const part = state.selectedNum ? byNum.get(state.selectedNum) : null;

  if (!part) {
    const legendHtml = Object.entries(CAT_COLOR)
      .map(([k, c]) => `<span class="cv-chip" style="cursor:default;"><span style="width:9px;height:9px;border-radius:50%;background:${c};display:inline-block;"></span>${k}</span>`)
      .join("");
    body.innerHTML = `
      <div style="background:#FFFFFF;border:1px solid #D3EBDD;border-radius:8px;padding:10px;">
        <div class="cv-sec-lbl">How to read this scene</div>
        <div style="color:#4B6B58;line-height:1.45;">
          Click <b>Look Inside</b> to open the cabinet door and inspect all 23 numbered modules. Click or double-click any part (or pin) to isolate it, fly the camera there, and read its live telemetry.
        </div>
      </div>
      <div style="background:#FFFFFF;border:1px solid #D3EBDD;border-radius:8px;padding:10px;">
        <div class="cv-sec-lbl">Category Legend</div>
        <div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:4px;">${legendHtml}</div>
      </div>
      <div>
        <div class="cv-sec-lbl">Parts Directory (${PARTS_CONTENT.length})</div>
        <input type="search" id="cvSearch" class="cv-search" placeholder="Search parts..." />
        <div id="cvPartsList" style="display:flex;flex-direction:column;gap:4px;margin-top:6px;"></div>
      </div>
    `;
  } else {
    const catCol = CAT_COLOR[part.category] || "#15803D";
    const connChips = (part.connects_to || [])
      .map((n) => {
        const target = byNum.get(n);
        return target ? `<button type="button" class="cv-chip" data-jump="${n}">#${n} ${target.label}</button>` : "";
      })
      .join("");
    body.innerHTML = `
      <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">
        <div style="display:flex;align-items:center;gap:6px;">
          <span class="cv-pin-num" style="background:${catCol};width:22px;height:22px;font-size:11px;">${part.num}</span>
          <div>
            <div style="font-weight:700;font-size:13px;">${part.label}</div>
            <div class="cv-mono" style="font-size:10px;color:${catCol};">${part.id} · ${part.category}</div>
          </div>
        </div>
        <div style="display:flex;gap:4px;">
          <button type="button" class="cv-btn" id="cvPrevPart" title="Previous part">‹</button>
          <button type="button" class="cv-btn" id="cvNextPart" title="Next part">›</button>
        </div>
      </div>
      <div style="background:#FFFFFF;border:1px solid #D3EBDD;border-radius:7px;padding:8px;">
        <div class="cv-sec-lbl">WHAT IT DOES</div>
        <div style="line-height:1.45;">${part.what}</div>
      </div>
      <div style="background:#FFFFFF;border:1px solid #D3EBDD;border-radius:7px;padding:8px;">
        <div class="cv-sec-lbl">ROLE IN CASGS-RV</div>
        <div style="line-height:1.45;">${part.role}</div>
      </div>
      <div style="background:#EAF7EF;border:1px solid #D3EBDD;border-radius:7px;padding:8px;">
        <div class="cv-sec-lbl">LIVE READOUT</div>
        <div class="cv-mono" id="cvLiveVal" style="font-weight:700;color:#15803D;">${liveTextForPart(part.num, lv)}</div>
        <canvas id="cvSpark" width="300" height="44" style="width:100%;height:44px;margin-top:6px;background:#FFFFFF;border:1px solid #D3EBDD;border-radius:4px;"></canvas>
      </div>
      <div style="background:#FFFFFF;border:1px solid #D3EBDD;border-radius:7px;padding:8px;">
        <div class="cv-sec-lbl">KEY FACTS</div>
        <div style="font-size:11px;color:#4B6B58;line-height:1.45;">
          • <b>Project value:</b> Vref = 800 V, C0 = 2.0 mF, Imax = ±45 A, Gate 2 ≥ 0.70.<br>
          • <b>Typical, illustrative:</b> Physical cabinet layout and enclosure dimensions.
        </div>
      </div>
      <div>
        <div class="cv-sec-lbl">CONNECTED TO</div>
        <div style="display:flex;flex-wrap:wrap;gap:5px;">${connChips}</div>
      </div>
      <button type="button" class="cv-btn" id="cvClearSel">← Back to Parts Directory</button>
    `;

    body.querySelector("#cvPrevPart").addEventListener("click", () => selectPartByNum(part.num > 1 ? part.num - 1 : 23));
    body.querySelector("#cvNextPart").addEventListener("click", () => selectPartByNum(part.num < 23 ? part.num + 1 : 1));
    body.querySelector("#cvClearSel").addEventListener("click", () => selectPartByNum(null));
    body.querySelectorAll("[data-jump]").forEach((b) => {
      b.addEventListener("click", () => selectPartByNum(Number(b.dataset.jump)));
    });
    return;
  }

  const listEl = body.querySelector("#cvPartsList");
  const searchEl = body.querySelector("#cvSearch");
  const fillList = (q = "") => {
    const ql = q.trim().toLowerCase();
    listEl.innerHTML = "";
    PARTS_CONTENT.filter((p) => !ql || p.label.toLowerCase().includes(ql) || p.id.toLowerCase().includes(ql) || p.category.toLowerCase().includes(ql)).forEach((p) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cv-list-item";
      btn.innerHTML = `<span class="cv-pin-num" style="background:${CAT_COLOR[p.category] || "#15803D"};">${p.num}</span><span style="flex:1;font-weight:600;">${p.label}</span><span class="cv-mono" style="font-size:10px;color:#4B6B58;">${p.category}</span>`;
      btn.addEventListener("click", () => selectPartByNum(p.num));
      listEl.appendChild(btn);
    });
  };
  fillList("");
  searchEl.addEventListener("input", () => fillList(searchEl.value));
}

function selectPartByNum(num) {
  state.selectedNum = num;
  const part = num ? byNum.get(num) : null;
  if (part && state.parts.has(part.node)) {
    if (!state.insideMode && part.node.startsWith("INT_")) {
      state.insideMode = true;
      const ib = state.container.querySelector("#cvInsideBtn");
      if (ib) ib.textContent = "Back to outside";
    }
    applySelectionDimming(part.node);
    focus(part.node);
  } else {
    applySelectionDimming(null);
  }
  renderSidePanel();
}

export function focus(nodeName) {
  if (camTweenFn && state.parts.has(nodeName)) {
    const obj = state.parts.get(nodeName).obj;
    const box = new THREE.Box3().setFromObject(obj);
    const center = new THREE.Vector3();
    const size = new THREE.Vector3();
    box.getCenter(center);
    box.getSize(size);
    const d = Math.max(0.75, size.length() * 1.9);
    camTweenFn(center.clone().add(new THREE.Vector3(d * 0.5, d * 0.35, d * 0.95)), center);
  }
}

export function init(containerId, initialData, options = {}) {
  if (state.disposeFn) state.disposeFn();
  injectStyles();

  const container = typeof containerId === "string" ? document.getElementById(containerId) : containerId;
  state.container = container;
  state.scenariosMap = options.scenarios || null;

  container.innerHTML = `
    <div class="cv-shell">
      <div class="cv-topbar">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="cv-badge cv-mono" style="color:#D97706;">⚠ OFFLINE SIMULATION - HARDWARE DISCONNECTED</span>
          <span class="cv-badge cv-mono" id="cvDecision">⏸ HOLD</span>
          <span class="cv-mono" id="cvReason" style="color:#4B6B58;"></span>
        </div>
        <div class="cv-mono" style="display:flex;gap:12px;flex-wrap:wrap;">
          <span>V<sub>dc</sub>: <b id="cvVdc" style="color:#15803D;">800.0 V</b></span>
          <span>I: <b id="cvIdc">0.0 A</b></span>
          <span>Kp/Ki: <b id="cvGains">1.76 / 114.5</b></span>
        </div>
      </div>
      <div class="cv-main" id="cvMainGrid">
        <div class="cv-viewport" id="cvViewport">
          <div class="cv-tooltip" id="cvTooltip"></div>
          <div class="cv-tour-cap cv-mono" id="cvTourCaption"></div>
        </div>
        <aside class="cv-sidebar" id="cvSidebar">
          <div class="cv-panel-head">
            <span class="cv-mono" style="font-size:11px;font-weight:700;">CASGS-RV INSPECTOR</span>
            <button type="button" class="cv-btn" id="cvCollapsePanel">Hide</button>
          </div>
          <div class="cv-panel-body" id="cvPanelBody"></div>
        </aside>
      </div>
      <div class="cv-controls" id="cvScenBar" style="display:${state.scenariosMap ? "flex" : "none"};"></div>
      <div class="cv-controls">
        <button type="button" class="cv-btn primary" id="cvInsideBtn">Look Inside</button>
        <button type="button" class="cv-btn" id="cvTourBtn" aria-pressed="false">Follow the Energy (1→12)</button>
        <button type="button" class="cv-btn" id="cvExplodeBtn" title="Shortcut: E">Explode</button>
        <input type="range" min="0" max="100" value="0" class="cv-slider" id="cvExplodeSlider" style="width:90px;" aria-label="Explode amount" />
        <button type="button" class="cv-btn" id="cvXrayBtn" aria-pressed="false" title="Shortcut: X">X-Ray</button>
        <button type="button" class="cv-btn" id="cvLabelsBtn" title="Shortcut: L">Labels: All</button>
        <button type="button" class="cv-btn" id="cvOrbitBtn" aria-pressed="false" title="Shortcut: O">Auto-Orbit</button>
        <button type="button" class="cv-btn" id="cvResetBtn" title="Shortcut: R">Reset</button>
        <label class="cv-mono" style="font-size:10.5px;">FOV <input type="range" min="20" max="70" value="36" class="cv-slider" id="cvFovSlider" style="width:70px;" /></label>
        <select id="cvPresetSelect" class="cv-btn" aria-label="Camera preset">
          <option value="home">View: Home</option>
          <option value="front">View: Front</option>
          <option value="side">View: Side</option>
          <option value="top">View: Top</option>
          <option value="inside">View: Inside</option>
          <option value="power">View: Power-flow</option>
        </select>
      </div>
    </div>
  `;

  setScenario(initialData || {});

  const scenBar = container.querySelector("#cvScenBar");
  if (state.scenariosMap) {
    Object.keys(state.scenariosMap).forEach((name) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "cv-btn";
      b.textContent = name;
      b.setAttribute("aria-pressed", initialData && initialData.scenario && initialData.scenario.name === name ? "true" : "false");
      b.addEventListener("click", () => {
        setScenario(state.scenariosMap[name]);
        scenBar.querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", x === b ? "true" : "false"));
      });
      scenBar.appendChild(b);
    });
  }

  const viewport = container.querySelector("#cvViewport");
  if (!hasWebGL()) {
    viewport.innerHTML = `<div style="padding:24px;text-align:center;color:#D97706;">WebGL unavailable — static 2D fallback.</div>`;
    renderSidePanel();
    return;
  }

  const w0 = viewport.clientWidth || 860;
  const h0 = viewport.clientHeight || 560;
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setSize(w0, h0);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.02;
  viewport.appendChild(renderer.domElement);

  const labelRenderer = new CSS2DRenderer();
  labelRenderer.setSize(w0, h0);
  labelRenderer.domElement.style.position = "absolute";
  labelRenderer.domElement.style.top = "0";
  labelRenderer.domElement.style.left = "0";
  labelRenderer.domElement.style.pointerEvents = "none";
  viewport.appendChild(labelRenderer.domElement);

  const scene = new THREE.Scene();
  let pmrem = null;
  try {
    pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  } catch {
    pmrem = null;
  }

  const ground = new THREE.Mesh(
    new THREE.PlaneGeometry(24, 16),
    new THREE.MeshStandardMaterial({ color: 0xeaf7ef, roughness: 0.92 })
  );
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  scene.add(ground);

  const grid = new THREE.GridHelper(22, 22, 0xd3ebdd, 0xe3f2e9);
  grid.position.y = 0.005;
  scene.add(grid);

  // Three-point studio lighting + 2048 soft shadows
  scene.add(new THREE.HemisphereLight(0xffffff, 0xdcfce7, 0.72));
  const keyLight = new THREE.DirectionalLight(0xffffff, 1.05);
  keyLight.position.set(4, 8, 6);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.set(2048, 2048);
  scene.add(keyLight);
  const rimLight = new THREE.DirectionalLight(0xdcfce7, 0.45);
  rimLight.position.set(-5, 4, -5);
  scene.add(rimLight);

  const camera = new THREE.PerspectiveCamera(36, w0 / h0, 0.02, 80);
  camera.position.set(...CAM_PRESETS.home.pos);
  cameraRef = camera;

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.maxPolarAngle = Math.PI * 0.495;
  controls.zoomToCursor = true;
  controls.minDistance = 0.25;
  controls.maxDistance = 18;
  controls.target.set(...CAM_PRESETS.home.target);
  controlsRef = controls;

  let tween = null;
  camTweenFn = (pos, target) => {
    tween = {
      startPos: camera.position.clone(),
      endPos: pos.clone(),
      startTgt: controls.target.clone(),
      endTgt: target.clone(),
      t: 0,
      dur: 0.8,
    };
  };

  state.parts.clear();
  state.pins = [];
  const mats = createSharedMaterials();
  const chargerRoot = new THREE.Group();
  scene.add(chargerRoot);

  const exterior = buildExteriorAndEV(scene, mats, state.parts, PART_META);
  const internals = buildInternals(chargerRoot, mats, state.parts, PART_META);

  // Build numbered CSS2DRenderer pins for all 23 parts
  PARTS_CONTENT.forEach((p) => {
    const entry = state.parts.get(p.node);
    if (!entry) return;
    const el = document.createElement("div");
    el.className = "cv-pin";
    const col = CAT_COLOR[p.category] || "#15803D";
    el.innerHTML = `<div class="cv-pin-pill"><span class="cv-pin-num" style="background:${col};">${p.num}</span><span class="cv-pin-name">${p.label}</span></div><div class="cv-pin-line"></div>`;
    el.addEventListener("click", (ev) => {
      ev.stopPropagation();
      selectPartByNum(p.num);
    });
    const pinObj = new CSS2DObject(el);
    pinObj.position.set(0, 0.14, 0);
    entry.obj.add(pinObj);
    state.pins.push({ num: p.num, node: p.node, connects: p.connects_to || [], obj: pinObj, el });
  });

  renderSidePanel();

  // Wire controls & keyboard shortcuts
  const insideBtn = container.querySelector("#cvInsideBtn");
  const tourBtn = container.querySelector("#cvTourBtn");
  const tourCap = container.querySelector("#cvTourCaption");
  const exSlider = container.querySelector("#cvExplodeSlider");
  const exBtn = container.querySelector("#cvExplodeBtn");
  const xrayBtn = container.querySelector("#cvXrayBtn");
  const labelsBtn = container.querySelector("#cvLabelsBtn");
  const orbitBtn = container.querySelector("#cvOrbitBtn");
  const resetBtn = container.querySelector("#cvResetBtn");
  const fovSlider = container.querySelector("#cvFovSlider");
  const presetSel = container.querySelector("#cvPresetSelect");
  const tooltip = container.querySelector("#cvTooltip");

  function setInside(on) {
    state.insideMode = Boolean(on);
    insideBtn.textContent = state.insideMode ? "Back to outside" : "Look Inside";
    const c = state.insideMode ? CAM_PRESETS.inside : CAM_PRESETS.home;
    camTweenFn(new THREE.Vector3(...c.pos), new THREE.Vector3(...c.target));
  }

  insideBtn.addEventListener("click", () => {
    state.tourActive = false;
    tourBtn.setAttribute("aria-pressed", "false");
    tourCap.style.display = "none";
    setInside(!state.insideMode);
  });

  tourBtn.addEventListener("click", () => {
    state.tourActive = !state.tourActive;
    tourBtn.setAttribute("aria-pressed", String(state.tourActive));
    if (state.tourActive) {
      state.tourIdx = 0;
      state.tourTimer = 0;
      state.insideMode = true;
      insideBtn.textContent = "Back to outside";
      selectPartByNum(1);
      tourCap.textContent = "Follow the energy: #1 Grid Feed & Transformer";
      tourCap.style.display = "block";
    } else {
      tourCap.style.display = "none";
    }
  });

  exSlider.addEventListener("input", () => {
    const t = Number(exSlider.value) / 100;
    explode(t);
    exBtn.textContent = t > 0.5 ? "Assemble" : "Explode";
  });
  exBtn.addEventListener("click", () => {
    const nxt = state.explodeT > 0.5 ? 0 : 1;
    explode(nxt);
    exBtn.textContent = nxt > 0.5 ? "Assemble" : "Explode";
  });
  xrayBtn.addEventListener("click", () => {
    state.xray = !state.xray;
    xrayBtn.setAttribute("aria-pressed", String(state.xray));
  });
  labelsBtn.addEventListener("click", () => {
    state.labelMode = state.labelMode === "all" ? "selected" : state.labelMode === "selected" ? "off" : "all";
    labelsBtn.textContent = `Labels: ${state.labelMode === "all" ? "All" : state.labelMode === "selected" ? "Selected" : "Off"}`;
  });
  orbitBtn.addEventListener("click", () => {
    state.autoOrbit = !state.autoOrbit;
    controls.autoRotate = state.autoOrbit;
    orbitBtn.setAttribute("aria-pressed", String(state.autoOrbit));
  });
  resetBtn.addEventListener("click", () => {
    selectPartByNum(null);
    explode(0);
    setInside(false);
  });
  fovSlider.addEventListener("input", () => {
    camera.fov = Number(fovSlider.value);
    camera.updateProjectionMatrix();
  });
  presetSel.addEventListener("change", () => {
    const p = CAM_PRESETS[presetSel.value];
    if (p) {
      if (presetSel.value === "inside") setInside(true);
      else camTweenFn(new THREE.Vector3(...p.pos), new THREE.Vector3(...p.target));
    }
  });

  container.querySelector("#cvCollapsePanel").addEventListener("click", () => {
    const gridEl = container.querySelector("#cvMainGrid");
    const sb = container.querySelector("#cvSidebar");
    const collapsed = gridEl.classList.toggle("collapsed");
    sb.style.display = collapsed ? "none" : "flex";
    setTimeout(onResize, 50);
  });

  // Keyboard shortcuts
  const onKeyDown = (e) => {
    if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
    const k = e.key.toLowerCase();
    if (k === "r") resetBtn.click();
    else if (k === "e") exBtn.click();
    else if (k === "x") xrayBtn.click();
    else if (k === "l") labelsBtn.click();
    else if (k === "o") orbitBtn.click();
    else if (k === "h") camTweenFn(new THREE.Vector3(...CAM_PRESETS.home.pos), new THREE.Vector3(...CAM_PRESETS.home.target));
  };
  window.addEventListener("keydown", onKeyDown);

  // Raycaster hover, click, dblclick, click empty space = deselect
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  const pickables = Array.from(state.parts.values()).map((p) => p.obj);
  const findPartName = (obj) => {
    let cur = obj;
    while (cur) {
      if (cur.name && state.parts.has(cur.name)) return cur.name;
      cur = cur.parent;
    }
    return null;
  };

  renderer.domElement.addEventListener("pointermove", (e) => {
    const r = renderer.domElement.getBoundingClientRect();
    pointer.x = ((e.clientX - r.left) / r.width) * 2 - 1;
    pointer.y = -((e.clientY - r.top) / r.height) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(pickables, true);
    state.hoveredNode = hits.length ? findPartName(hits[0].object) : null;
    if (state.hoveredNode) {
      const part = PARTS_CONTENT.find((p) => p.node === state.hoveredNode);
      const lv = getLiveValues();
      tooltip.style.display = "block";
      tooltip.style.left = `${Math.min(r.width - 210, e.clientX - r.left + 12)}px`;
      tooltip.style.top = `${Math.max(8, e.clientY - r.top - 12)}px`;
      tooltip.innerHTML = part ? `<b>#${part.num} ${part.label}</b><div class="cv-mono" style="color:#15803D;margin-top:2px;">${liveTextForPart(part.num, lv)}</div>` : state.hoveredNode;
      renderer.domElement.style.cursor = "pointer";
    } else {
      tooltip.style.display = "none";
      renderer.domElement.style.cursor = "grab";
    }
  });

  renderer.domElement.addEventListener("click", () => {
    if (!state.hoveredNode) {
      selectPartByNum(null);
      return;
    }
    const part = PARTS_CONTENT.find((p) => p.node === state.hoveredNode);
    if (part) selectPartByNum(part.num);
    else if (!state.insideMode && (state.hoveredNode === "CHG_Shell" || state.hoveredNode === "CHG_Door")) setInside(true);
  });

  renderer.domElement.addEventListener("dblclick", () => {
    if (state.hoveredNode) focus(state.hoveredNode);
  });

  const onResize = () => {
    if (!viewport.clientWidth || !viewport.clientHeight) return;
    camera.aspect = viewport.clientWidth / viewport.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(viewport.clientWidth, viewport.clientHeight);
    labelRenderer.setSize(viewport.clientWidth, viewport.clientHeight);
  };
  window.addEventListener("resize", onResize);
  const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(() => onResize()) : null;
  if (ro) ro.observe(viewport);

  const vdcEl = container.querySelector("#cvVdc");
  const idcEl = container.querySelector("#cvIdc");
  const gainsEl = container.querySelector("#cvGains");

  let rafId = null;
  let lastT = performance.now();

  function updateLabelsDeclutter() {
    if (state.labelMode === "off") {
      state.pins.forEach((p) => (p.obj.visible = false));
      return;
    }
    const selPart = state.selectedNum ? byNum.get(state.selectedNum) : null;
    const allowedSet = selPart ? new Set([selPart.num, ...(selPart.connects_to || [])]) : null;
    const w = viewport.clientWidth;
    const h = viewport.clientHeight;
    const placed = [];
    let count = 0;

    // Sort priority: selected first, then ascending number
    const ordered = [...state.pins].sort((a, b) => {
      if (a.num === state.selectedNum) return -1;
      if (b.num === state.selectedNum) return 1;
      return a.num - b.num;
    });

    const wp = new THREE.Vector3();
    for (const pin of ordered) {
      if (state.labelMode === "selected" && (!allowedSet || !allowedSet.has(pin.num))) {
        pin.obj.visible = false;
        continue;
      }
      if (count >= 12) {
        pin.obj.visible = false;
        continue;
      }
      pin.obj.getWorldPosition(wp);
      const dist = wp.distanceTo(camera.position);
      wp.project(camera);
      if (wp.z > 1 || wp.x < -0.95 || wp.x > 0.95 || wp.y < -0.95 || wp.y > 0.95) {
        pin.obj.visible = false;
        continue;
      }
      const sx = (wp.x * 0.5 + 0.5) * w;
      const sy = (-wp.y * 0.5 + 0.5) * h;
      const overlaps = placed.some((b) => Math.abs(sx - b.x) < 115 && Math.abs(sy - b.y) < 26);
      if (overlaps && pin.num !== state.selectedNum) {
        pin.obj.visible = false;
        continue;
      }
      pin.obj.visible = true;
      pin.el.style.opacity = String(Math.max(0.45, Math.min(1.0, 1.3 - dist / 14)));
      placed.push({ x: sx, y: sy });
      count++;
    }
  }

  function tick(now) {
    rafId = requestAnimationFrame(tick);
    if (document.hidden) {
      lastT = now;
      return;
    }
    const dt = Math.min(0.05, (now - lastT) / 1000);
    lastT = now;

    if (state.playing) state.simProgress = (state.simProgress + dt * 0.08) % 1.0;

    if (state.tourActive) {
      state.tourTimer += dt;
      if (state.tourTimer > 2.8) {
        state.tourTimer = 0;
        state.tourIdx = (state.tourIdx + 1) % 12;
        const num = state.tourIdx + 1;
        const p = byNum.get(num);
        selectPartByNum(num);
        if (p) tourCap.textContent = `Follow the energy: #${num} ${p.label}`;
      }
    }

    const lv = getLiveValues();
    vdcEl.textContent = `${lv.vdc.toFixed(1)} V`;
    vdcEl.style.color = lv.vdc < 720 || lv.vdc > 880 ? COLORS.trip : lv.vdc < 760 || lv.vdc > 840 ? COLORS.hold : COLORS.primary;
    idcEl.textContent = `${lv.current.toFixed(1)} A`;
    gainsEl.textContent = `${Number(lv.kp).toFixed(2)} / ${Number(lv.ki).toFixed(1)}`;

    // Live panel readout & sparkline
    const liveValEl = container.querySelector("#cvLiveVal");
    const sparkEl = container.querySelector("#cvSpark");
    if (liveValEl && state.selectedNum) {
      liveValEl.textContent = liveTextForPart(state.selectedNum, lv);
    }
    if (sparkEl) {
      const sctx = sparkEl.getContext("2d");
      sctx.clearRect(0, 0, 300, 44);
      sctx.strokeStyle = "#15803D";
      sctx.lineWidth = 1.8;
      sctx.beginPath();
      const arr = lv.vArr;
      for (let i = 0; i <= lv.idx; i++) {
        const x = (i / Math.max(1, arr.length - 1)) * 300;
        const y = 44 - ((arr[i] - 700) / 200) * 44;
        if (i === 0) sctx.moveTo(x, y);
        else sctx.lineTo(x, y);
      }
      sctx.stroke();
    }

    exterior.update(dt, {
      insideMode: state.insideMode,
      xray: state.xray,
      current: lv.current,
      gridPu: lv.gridPu,
      decision: String(lv.app.decision || "HOLD").toUpperCase(),
      socProgress: state.simProgress,
    });

    internals.update(dt, {
      vdc: lv.vdc,
      current: lv.current,
      gridPu: lv.gridPu,
      vArr: lv.vArr,
      progress: state.simProgress,
      approval: lv.app,
      kp: lv.kp,
      ki: lv.ki,
      insideMode: state.insideMode,
    });

    if (tween) {
      tween.t += dt / tween.dur;
      const e = 1 - Math.pow(1 - Math.min(1, tween.t), 3);
      camera.position.lerpVectors(tween.startPos, tween.endPos, e);
      controls.target.lerpVectors(tween.startTgt, tween.endTgt, e);
      if (tween.t >= 1) tween = null;
    }

    controls.update();
    updateLabelsDeclutter();
    renderer.render(scene, camera);
    labelRenderer.render(scene, camera);
  }
  rafId = requestAnimationFrame(tick);

  state.disposeFn = () => {
    cancelAnimationFrame(rafId);
    window.removeEventListener("resize", onResize);
    if (ro) ro.disconnect();
    window.removeEventListener("keydown", onKeyDown);
    internals.dispose();
    if (pmrem) pmrem.dispose();
    controls.dispose();
    renderer.dispose();
  };
}

if (typeof window !== "undefined") {
  window.CASGSScene = { init, setScenario, explode, focus };
}
