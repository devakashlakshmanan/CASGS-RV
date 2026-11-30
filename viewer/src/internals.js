import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { makeLabelPlateTexture } from "./materials.js";

function regPart(partsMap, obj, meta) {
  partsMap.set(obj.name, {
    obj,
    restPos: obj.position.clone(),
    dir: new THREE.Vector3(...(meta.dir || [0, 1, 0])).normalize(),
    dist: meta.dist || 0.75,
    role: meta.role || "acdc",
    layer: meta.layer || "power",
  });
}

const EDGE_MAT = new THREE.LineBasicMaterial({ color: 0x0b2b1a, transparent: true, opacity: 0.25 });

function addEdgeLines(grp) {
  grp.traverse((child) => {
    if (child.isMesh && child.geometry && !child.userData.noEdges) {
      const edges = new THREE.EdgesGeometry(child.geometry, 25);
      const line = new THREE.LineSegments(edges, EDGE_MAT);
      line.raycast = () => {};
      child.add(line);
    }
  });
}

function makeRounded(w, h, d, mat, r = 0.015) {
  const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 3, r), mat);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
}

export function buildInternals(parentGroup, mats, partsMap, partMeta) {
  const root = new THREE.Group();
  root.name = "_InternalsRoot";
  parentGroup.add(root);

  const fanRotors = [];
  const capFillMats = [];
  const acdcLeds = [];
  let piLedMat = null;
  let acInputDimMat = null;

  const add = (grp, name) => {
    grp.name = name;
    root.add(grp);
    regPart(partsMap, grp, partMeta[name] || {});
    return grp;
  };

  // 1. Lower-left: INT_ACInputTerminal, INT_Breaker, INT_Contactors, INT_EMIFilter
  const acIn = add(new THREE.Group(), "INT_ACInputTerminal");
  acIn.position.set(-0.26, 0.24, 0.08);
  acInputDimMat = mats.copper.clone();
  acIn.add(makeRounded(0.18, 0.10, 0.14, mats.darkMetal, 0.01));
  for (let i = -1; i <= 1; i++) {
    const screw = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.016, 0.04, 12), acInputDimMat);
    screw.position.set(i * 0.05, 0.06, 0);
    acIn.add(screw);
  }

  const brk = add(new THREE.Group(), "INT_Breaker");
  brk.position.set(-0.26, 0.40, 0.10);
  brk.add(makeRounded(0.16, 0.14, 0.12, mats.whiteCoat, 0.01));
  const toggle = makeRounded(0.08, 0.03, 0.04, mats.redAlert, 0.005);
  toggle.position.set(0, 0.01, 0.07);
  brk.add(toggle);

  const cont = add(new THREE.Group(), "INT_Contactors");
  cont.position.set(-0.04, 0.28, 0.10);
  cont.add(makeRounded(0.16, 0.14, 0.14, mats.darkMetal, 0.01));
  const bridge = makeRounded(0.12, 0.03, 0.04, mats.copper, 0.004);
  bridge.position.set(0, 0.06, 0.04);
  cont.add(bridge);

  const emi = add(new THREE.Group(), "INT_EMIFilter");
  emi.position.set(-0.24, 0.58, 0.08);
  emi.add(makeRounded(0.18, 0.12, 0.14, mats.brushedMetal, 0.01));
  const choke = new THREE.Mesh(new THREE.TorusGeometry(0.035, 0.012, 10, 20), mats.copper);
  choke.position.set(-0.03, 0.07, 0.02);
  emi.add(choke);
  const xCap = makeRounded(0.05, 0.05, 0.04, mats.aiCyan, 0.005);
  xCap.position.set(0.05, 0.07, 0.02);
  emi.add(xCap);

  // 2. Left-middle: INT_ACDC_Module (with switch packages + gate-driver board + LEDs)
  const acdc = add(new THREE.Group(), "INT_ACDC_Module");
  acdc.position.set(-0.22, 0.90, 0.04);
  acdc.add(makeRounded(0.34, 0.34, 0.22, mats.brushedMetal, 0.015));
  const gdBoard = makeRounded(0.28, 0.24, 0.02, mats.pcb, 0.005);
  gdBoard.position.set(0, 0, 0.12);
  acdc.add(gdBoard);
  for (let i = 0; i < 6; i++) {
    const pkg = makeRounded(0.04, 0.06, 0.02, mats.rubber, 0.003);
    pkg.position.set(-0.10 + (i % 3) * 0.10, i < 3 ? 0.05 : -0.05, 0.135);
    acdc.add(pkg);
  }
  for (let i = 0; i < 4; i++) {
    const lMat = new THREE.MeshBasicMaterial({ color: 0x22c55e });
    const led = new THREE.Mesh(new THREE.SphereGeometry(0.012, 8, 8), lMat);
    led.position.set(-0.09 + i * 0.06, 0.14, 0.135);
    acdc.add(led);
    acdcLeds.push(lMat);
  }

  // 3. Behind AC/DC: INT_HeatSink (extruded fins) + INT_Fan_1 / INT_Fan_2
  const hs = add(new THREE.Group(), "INT_HeatSink");
  hs.position.set(0, 0.95, -0.22);
  hs.add(makeRounded(0.68, 0.44, 0.03, mats.brushedMetal, 0.005));
  const finGeo = new THREE.BoxGeometry(0.012, 0.42, 0.09);
  const fins = new THREE.InstancedMesh(finGeo, mats.brushedMetal, 14);
  const fDummy = new THREE.Object3D();
  for (let i = 0; i < 14; i++) {
    fDummy.position.set(-0.30 + i * 0.046, 0, -0.055);
    fDummy.updateMatrix();
    fins.setMatrixAt(i, fDummy.matrix);
  }
  fins.instanceMatrix.needsUpdate = true;
  hs.add(fins);

  const buildFan = (name, xPos) => {
    const fg = add(new THREE.Group(), name);
    fg.position.set(xPos, 1.32, -0.22);
    const shroud = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 0.05, 24, 1, true), mats.darkMetal);
    shroud.rotation.x = Math.PI / 2;
    fg.add(shroud);
    const guard = new THREE.Mesh(new THREE.TorusGeometry(0.105, 0.006, 8, 24), mats.brushedMetal);
    guard.position.z = 0.028;
    fg.add(guard);
    const rotor = new THREE.Group();
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, 0.04, 14), mats.greenAccent);
    hub.rotation.x = Math.PI / 2;
    rotor.add(hub);
    for (let b = 0; b < 5; b++) {
      const blade = makeRounded(0.022, 0.075, 0.006, mats.rubber, 0.002);
      const ang = (b / 5) * Math.PI * 2;
      blade.position.set(Math.cos(ang) * 0.055, Math.sin(ang) * 0.055, 0);
      blade.rotation.z = ang;
      blade.rotation.x = 0.35;
      rotor.add(blade);
    }
    fg.add(rotor);
    fanRotors.push(rotor);
  };
  buildFan("INT_Fan_1", -0.18);
  buildFan("INT_Fan_2", 0.18);

  // 4. Centre: INT_DCLink_CapBank + 6 cylindrical capacitors + INT_Busbars
  const capBank = add(new THREE.Group(), "INT_DCLink_CapBank");
  capBank.position.set(0, 0.62, 0.06);
  capBank.add(makeRounded(0.34, 0.04, 0.24, mats.greenAccent, 0.008));

  for (let i = 0; i < 6; i++) {
    const cap = add(new THREE.Group(), `INT_DCLink_Cap_${i + 1}`);
    const cx = -0.11 + (i % 3) * 0.11;
    const cz = i < 3 ? 0.01 : 0.12;
    cap.position.set(cx, 0.77, cz);
    const body = new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.042, 0.22, 20), mats.darkMetal);
    cap.add(body);
    const glowMat = new THREE.MeshStandardMaterial({ color: 0x15803d, emissive: 0x15803d, emissiveIntensity: 0.25, roughness: 0.3 });
    const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(0.044, 0.044, 0.14, 20), glowMat);
    sleeve.position.y = -0.02;
    cap.add(sleeve);
    capFillMats.push(glowMat);
    for (const tx of [-0.015, 0.015]) {
      const term = new THREE.Mesh(new THREE.CylinderGeometry(0.007, 0.007, 0.025, 10), mats.copper);
      term.position.set(tx, 0.12, 0);
      cap.add(term);
    }
  }

  const busbars = add(new THREE.Group(), "INT_Busbars");
  busbars.position.set(0, 0.90, 0.12);
  const posBus = makeRounded(0.56, 0.03, 0.014, mats.copper, 0.003);
  posBus.position.y = 0.025;
  const negBus = makeRounded(0.56, 0.03, 0.014, mats.copper, 0.003);
  negBus.position.y = -0.025;
  busbars.add(posBus, negBus);

  // 5. Right-middle: INT_DCDC_Module (isolation transformer with helix coil) + separate INT_Inductor (#10)
  const dcdc = add(new THREE.Group(), "INT_DCDC_Module");
  dcdc.position.set(0.24, 0.90, 0.04);
  dcdc.add(makeRounded(0.30, 0.30, 0.22, mats.brushedMetal, 0.015));
  const core = makeRounded(0.14, 0.14, 0.10, mats.darkMetal, 0.008);
  core.position.set(0, 0.02, 0.13);
  dcdc.add(core);
  const helixPts = [];
  for (let i = 0; i <= 48; i++) {
    const a = (i / 48) * Math.PI * 8;
    helixPts.push(new THREE.Vector3(Math.cos(a) * 0.055, -0.04 + (i / 48) * 0.12, 0.13 + Math.sin(a) * 0.055));
  }
  const helixTube = new THREE.Mesh(
    new THREE.TubeGeometry(new THREE.CatmullRomCurve3(helixPts), 48, 0.007, 8, false),
    mats.copper
  );
  dcdc.add(helixTube);

  const indGrp = add(new THREE.Group(), "INT_Inductor");
  indGrp.position.set(0.24, 0.60, 0.12);
  indGrp.add(makeRounded(0.12, 0.10, 0.10, mats.darkMetal, 0.008));
  const indTorus = new THREE.Mesh(new THREE.TorusGeometry(0.042, 0.014, 10, 20), mats.copper);
  indTorus.position.set(0, 0, 0.06);
  indGrp.add(indTorus);

  // 6. Top: INT_Controller_PCB + INT_SensorModule
  const ctrl = add(new THREE.Group(), "INT_Controller_PCB");
  ctrl.position.set(-0.18, 1.58, 0.06);
  ctrl.add(makeRounded(0.28, 0.22, 0.018, mats.pcb, 0.004));
  const dsp = makeRounded(0.065, 0.065, 0.014, mats.rubber, 0.003);
  dsp.position.set(0, 0, 0.015);
  ctrl.add(dsp);
  const smd = new THREE.InstancedMesh(new THREE.BoxGeometry(0.022, 0.015, 0.01), mats.darkMetal, 8);
  for (let i = 0; i < 8; i++) {
    fDummy.position.set(-0.09 + (i % 4) * 0.06, i < 4 ? 0.07 : -0.07, 0.012);
    fDummy.updateMatrix();
    smd.setMatrixAt(i, fDummy.matrix);
  }
  smd.instanceMatrix.needsUpdate = true;
  ctrl.add(smd);
  piLedMat = new THREE.MeshBasicMaterial({ color: 0x22c55e });
  const piLed = new THREE.Mesh(new THREE.SphereGeometry(0.014, 10, 10), piLedMat);
  piLed.position.set(0.10, 0.08, 0.016);
  ctrl.add(piLed);

  const sensor = add(new THREE.Group(), "INT_SensorModule");
  sensor.position.set(0.20, 1.58, 0.08);
  sensor.add(makeRounded(0.20, 0.16, 0.02, mats.greenAccent, 0.005));
  for (const hx of [-0.045, 0.045]) {
    const hall = new THREE.Mesh(new THREE.TorusGeometry(0.032, 0.01, 10, 20), mats.aiCyan);
    hall.position.set(hx, -0.02, 0.025);
    sensor.add(hall);
  }

  // 7. Lower-right: INT_OutputFuse + Cable gland
  const fuse = add(new THREE.Group(), "INT_OutputFuse");
  fuse.position.set(0.26, 0.36, 0.08);
  fuse.add(makeRounded(0.18, 0.14, 0.12, mats.whiteCoat, 0.01));
  const fuseCyl = new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.11, 14), mats.copper);
  fuseCyl.rotation.z = Math.PI / 2;
  fuseCyl.position.z = 0.07;
  fuse.add(fuseCyl);
  const gland = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.032, 0.08, 14), mats.rubber);
  gland.rotation.z = Math.PI / 2;
  gland.position.set(0.12, 0, 0);
  fuse.add(gland);

  // 8. INT_Harness: thin control wiring tubes
  const harness = add(new THREE.Group(), "INT_Harness");
  const wirePaths = [
    { pts: [[0.20, 1.58, 0.10], [0.02, 1.62, 0.12], [-0.18, 1.58, 0.10]], mat: mats.aiCyan },
    { pts: [[-0.18, 1.50, 0.08], [-0.24, 1.25, 0.12], [-0.22, 1.05, 0.14]], mat: mats.greenLight },
    { pts: [[-0.18, 1.50, 0.08], [0.05, 1.25, 0.12], [0.24, 1.05, 0.14]], mat: mats.greenLight },
    { pts: [[-0.12, 1.58, 0.10], [0.0, 1.52, 0.28]], mat: mats.copper },
  ];
  wirePaths.forEach((wp) => {
    const curve = new THREE.CatmullRomCurve3(wp.pts.map((p) => new THREE.Vector3(...p)));
    harness.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 16, 0.008, 6, false), wp.mat));
  });

  // 9. Floating Oscilloscope & Gate Status Panels (inside view)
  const scopeCanvas = document.createElement("canvas");
  scopeCanvas.width = 320;
  scopeCanvas.height = 160;
  const scopeCtx = scopeCanvas.getContext("2d");
  const scopeTex = new THREE.CanvasTexture(scopeCanvas);
  const scopePlane = new THREE.Mesh(
    new THREE.PlaneGeometry(0.46, 0.23),
    new THREE.MeshBasicMaterial({ map: scopeTex, side: THREE.DoubleSide })
  );
  scopePlane.position.set(0.0, 1.18, 0.28);
  root.add(scopePlane);

  const gateCanvas = document.createElement("canvas");
  gateCanvas.width = 360;
  gateCanvas.height = 140;
  const gateCtx = gateCanvas.getContext("2d");
  const gateTex = new THREE.CanvasTexture(gateCanvas);

  // #23 AI_Supervisor: translucent cyan floating software panel near Controller PCB
  const aiSupGrp = add(new THREE.Group(), "AI_Supervisor");
  aiSupGrp.position.set(-0.02, 1.84, 0.22);
  const aiBackdrop = new THREE.Mesh(
    new THREE.PlaneGeometry(0.54, 0.21),
    new THREE.MeshBasicMaterial({ color: 0x0891b2, transparent: true, opacity: 0.18, side: THREE.DoubleSide, depthWrite: false })
  );
  aiBackdrop.userData.noEdges = true;
  aiSupGrp.add(aiBackdrop);
  const gatePlane = new THREE.Mesh(
    new THREE.PlaneGeometry(0.50, 0.19),
    new THREE.MeshBasicMaterial({ map: gateTex, transparent: true, opacity: 0.92, side: THREE.DoubleSide })
  );
  gatePlane.position.z = 0.005;
  gatePlane.userData.noEdges = true;
  aiSupGrp.add(gatePlane);

  // Apply 25% opacity EdgesGeometry to all internal hardware parts
  addEdgeLines(root);

  // Label plate on cabinet interior
  const plateTex = makeLabelPlateTexture("CASGS-RV 30 kW", "800 V DC-LINK | ±45 A");
  const plate = new THREE.Mesh(new THREE.PlaneGeometry(0.28, 0.10), new THREE.MeshBasicMaterial({ map: plateTex }));
  plate.position.set(0, 0.45, -0.31);
  root.add(plate);

  // Busbar current pulse beads + Heatsink cyan airflow particles
  const pulseCount = 14;
  const pulseMat = new THREE.MeshBasicMaterial({ color: 0x15803d });
  const pulses = new THREE.InstancedMesh(new THREE.SphereGeometry(0.015, 8, 8), pulseMat, pulseCount);
  root.add(pulses);

  const airCount = 16;
  const airParticles = new THREE.InstancedMesh(
    new THREE.SphereGeometry(0.01, 6, 6),
    new THREE.MeshBasicMaterial({ color: 0x0891b2, transparent: true, opacity: 0.55 }),
    airCount
  );
  root.add(airParticles);

  let pulsePhase = 0;
  let airPhase = 0;

  function drawScope(vArr, progress) {
    scopeCtx.fillStyle = "#FFFFFF";
    scopeCtx.fillRect(0, 0, 320, 160);
    scopeCtx.strokeStyle = "#D3EBDD";
    scopeCtx.lineWidth = 2;
    scopeCtx.strokeRect(2, 2, 316, 156);
    const vToY = (v) => 160 - ((v - 700) / 200) * 160;
    scopeCtx.strokeStyle = "#DC2626";
    scopeCtx.setLineDash([4, 4]);
    scopeCtx.beginPath();
    scopeCtx.moveTo(0, vToY(880));
    scopeCtx.lineTo(320, vToY(880));
    scopeCtx.moveTo(0, vToY(720));
    scopeCtx.lineTo(320, vToY(720));
    scopeCtx.stroke();
    scopeCtx.strokeStyle = "#D97706";
    scopeCtx.beginPath();
    scopeCtx.moveTo(0, vToY(840));
    scopeCtx.lineTo(320, vToY(840));
    scopeCtx.moveTo(0, vToY(760));
    scopeCtx.lineTo(320, vToY(760));
    scopeCtx.stroke();
    scopeCtx.setLineDash([]);
    scopeCtx.strokeStyle = "#15803D";
    scopeCtx.lineWidth = 2.5;
    scopeCtx.beginPath();
    const maxI = Math.max(1, Math.floor(progress * (vArr.length - 1)));
    for (let i = 0; i <= maxI; i++) {
      const x = (i / Math.max(1, vArr.length - 1)) * 320;
      const y = vToY(vArr[i]);
      if (i === 0) scopeCtx.moveTo(x, y);
      else scopeCtx.lineTo(x, y);
    }
    scopeCtx.stroke();
    scopeTex.needsUpdate = true;
  }

  function drawGateHud(approval, kp, ki) {
    const dec = String((approval && approval.decision) || "HOLD").toUpperCase();
    gateCtx.fillStyle = "rgba(236, 254, 255, 0.92)";
    gateCtx.fillRect(0, 0, 360, 140);
    gateCtx.strokeStyle = "#0891B2";
    gateCtx.lineWidth = 4;
    gateCtx.strokeRect(2, 2, 356, 136);
    gateCtx.fillStyle = "#0891B2";
    gateCtx.font = "bold 12px monospace";
    gateCtx.fillText("SOFTWARE (PROPOSED COMPANION PROCESSOR)", 14, 22);
    gateCtx.fillStyle = dec === "APPROVE" ? "#15803D" : "#D97706";
    gateCtx.font = "bold 17px monospace";
    gateCtx.fillText(`DECISION: ${dec}`, 14, 46);
    gateCtx.font = "13px monospace";
    gateCtx.fillStyle = "#0B2B1A";
    gateCtx.fillText(`Kp=${Number(kp).toFixed(2)}  Ki=${Number(ki).toFixed(1)}`, 14, 72);
    gateCtx.fillText(`G1:PASS  G2:${dec === "APPROVE" ? "PASS" : "HOLD"}  G3:${dec === "APPROVE" ? "PASS" : "SKIP"}`, 14, 96);
    gateCtx.fillStyle = "#4B6B58";
    gateCtx.fillText(String((approval && approval.reason) || "").slice(0, 40), 14, 120);
    gateTex.needsUpdate = true;
  }

  return {
    update(dt, { vdc, current, gridPu, vArr, progress, approval, kp, ki, insideMode }) {
      scopePlane.visible = insideMode;
      gatePlane.visible = insideMode;

      // Spinning fans proportional to |current|
      const fanSpeed = 2.5 + Math.abs(current) * 0.45;
      fanRotors.forEach((r) => {
        r.rotation.z += dt * fanSpeed;
      });

      // Capacitor glow level & band color
      const capColor = vdc < 720 || vdc > 880 ? 0xdc2626 : vdc < 760 || vdc > 840 ? 0xd97706 : 0x15803d;
      const fillScale = Math.max(0.25, Math.min(1.15, (vdc - 700) / 200));
      capFillMats.forEach((m) => {
        m.color.setHex(capColor);
        m.emissive.setHex(capColor);
        m.emissiveIntensity = 0.25 + fillScale * 0.35;
      });

      // AC/DC switching LEDs & Grid sag dim on input terminal
      acdcLeds.forEach((m, idx) => {
        const on = Math.sin(performance.now() * 0.015 + idx * 1.4) > 0;
        m.color.setHex(on ? 0x22c55e : 0x15803d);
      });
      acInputDimMat.color.setHex(gridPu < 0.95 ? 0xd97706 : 0xc77d3a);
      if (piLedMat) piLedMat.color.setHex(String(approval?.decision).toUpperCase() === "APPROVE" ? 0x22c55e : 0xd97706);

      // Busbar current pulses
      const iAbs = Math.abs(current);
      const dir = current >= 0 ? 1 : -1;
      pulsePhase = (pulsePhase + dt * (0.4 + iAbs * 0.04) * dir + 1.0) % 1.0;
      pulseMat.color.setHex(iAbs >= 43 ? 0xdc2626 : iAbs >= 35 ? 0xd97706 : 0x15803d);
      for (let i = 0; i < pulseCount; i++) {
        const u = (i / pulseCount + pulsePhase) % 1.0;
        fDummy.position.set(-0.28 + u * 0.56, 0.90 + (i % 2 === 0 ? 0.025 : -0.025), 0.13);
        fDummy.updateMatrix();
        pulses.setMatrixAt(i, fDummy.matrix);
      }
      pulses.instanceMatrix.needsUpdate = true;

      // Airflow particles behind heatsink
      airPhase = (airPhase + dt * 0.65) % 1.0;
      for (let i = 0; i < airCount; i++) {
        const u = (i / airCount + airPhase) % 1.0;
        fDummy.position.set(-0.26 + ((i * 37) % 10) * 0.055, 0.72 + u * 0.68, -0.28);
        fDummy.updateMatrix();
        airParticles.setMatrixAt(i, fDummy.matrix);
      }
      airParticles.instanceMatrix.needsUpdate = true;

      if (insideMode) {
        drawScope(vArr, progress);
        drawGateHud(approval, kp, ki);
      }
    },
    dispose() {
      scopeTex.dispose();
      gateTex.dispose();
      plateTex.dispose();
    },
  };
}
