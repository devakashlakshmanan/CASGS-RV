import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

function regPart(partsMap, obj, meta) {
  partsMap.set(obj.name, {
    obj,
    restPos: obj.position.clone(),
    dir: new THREE.Vector3(...(meta.dir || [0, 1, 0])).normalize(),
    dist: meta.dist || 0.75,
    role: meta.role || "shell",
    layer: meta.layer || "power",
  });
}

export function buildExteriorAndEV(scene, mats, partsMap, partMeta) {
  const grp = new THREE.Group();
  scene.add(grp);

  // Ghost-capable shell material (depthWrite: false when transparent to avoid sorting artefacts)
  const shellMat = mats.whiteCoat.clone();
  const doorMat = mats.whiteCoat.clone();
  const sideMat = mats.whiteCoat.clone();

  // Charger Plinth
  const plinth = new THREE.Mesh(new RoundedBoxGeometry(0.98, 0.12, 0.78, 3, 0.01), mats.rubber);
  plinth.position.set(0, 0.06, 0);
  plinth.castShadow = true;
  plinth.receiveShadow = true;
  grp.add(plinth);

  // CHG_Shell (hollow cabinet open on front +Z and right +X for Door & SidePanel)
  const shell = new THREE.Group();
  shell.name = "CHG_Shell";
  const panels = [
    [[0.90, 1.84, 0.04], [0, 1.04, -0.34]], // Back
    [[0.04, 1.84, 0.70], [-0.43, 1.04, 0]], // Left
    [[0.90, 0.04, 0.70], [0, 1.94, 0]],     // Top
    [[0.90, 0.04, 0.70], [0, 0.14, 0]],     // Bottom
  ];
  panels.forEach(([sz, pos]) => {
    const m = new THREE.Mesh(new RoundedBoxGeometry(sz[0], sz[1], sz[2], 3, 0.012), shellMat);
    m.position.set(...pos);
    m.castShadow = true;
    m.receiveShadow = true;
    shell.add(m);
  });
  grp.add(shell);
  regPart(partsMap, shell, partMeta.CHG_Shell || {});

  // CHG_SidePanel (right side, slides off when Look Inside!)
  const sidePanel = new THREE.Group();
  sidePanel.name = "CHG_SidePanel";
  sidePanel.position.set(0.43, 1.04, 0);
  const sideBody = new THREE.Mesh(new RoundedBoxGeometry(0.04, 1.80, 0.66, 3, 0.01), sideMat);
  sideBody.castShadow = true;
  sidePanel.add(sideBody);
  const holster = new THREE.Mesh(new RoundedBoxGeometry(0.08, 0.22, 0.14, 3, 0.01), mats.greenAccent);
  holster.position.set(0.05, 0.10, 0.12);
  sidePanel.add(holster);
  grp.add(sidePanel);
  regPart(partsMap, sidePanel, partMeta.CHG_SidePanel || {});

  // CHG_Door (hinged on left edge X=-0.43, Z=0.35 so it swings open smoothly!)
  const door = new THREE.Group();
  door.name = "CHG_Door";
  door.position.set(-0.43, 1.04, 0.35);
  const doorPanel = new THREE.Mesh(new RoundedBoxGeometry(0.84, 1.78, 0.04, 3, 0.012), doorMat);
  doorPanel.position.set(0.42, 0, 0);
  doorPanel.castShadow = true;
  door.add(doorPanel);

  // Display, LED bar, E-stop, RFID mounted ON the hinged door as named groups (#18, #19, #20)
  const displayGrp = new THREE.Group();
  displayGrp.name = "CHG_Display";
  displayGrp.position.set(0.42, 0.44, 0.025);
  displayGrp.add(new THREE.Mesh(new RoundedBoxGeometry(0.44, 0.30, 0.025, 3, 0.008), mats.smokedGlass));
  door.add(displayGrp);
  regPart(partsMap, displayGrp, partMeta.CHG_Display || {});

  const rfidGrp = new THREE.Group();
  rfidGrp.name = "CHG_RFIDReader";
  rfidGrp.position.set(0.18, 0.20, 0.025);
  rfidGrp.add(new THREE.Mesh(new RoundedBoxGeometry(0.14, 0.10, 0.02, 2, 0.004), mats.greenAccent));
  const statusLedMat = new THREE.MeshBasicMaterial({ color: 0x22c55e });
  const statusBar = new THREE.Mesh(new RoundedBoxGeometry(0.64, 0.045, 0.025, 2, 0.005), statusLedMat);
  statusBar.position.set(0.24, 0.58, 0);
  rfidGrp.add(statusBar);
  door.add(rfidGrp);
  regPart(partsMap, rfidGrp, partMeta.CHG_RFIDReader || {});

  const estopGrp = new THREE.Group();
  estopGrp.name = "CHG_EStop";
  estopGrp.position.set(0.68, 0.20, 0.03);
  const eStop = new THREE.Mesh(new THREE.CylinderGeometry(0.036, 0.036, 0.04, 16), mats.redAlert);
  eStop.rotation.x = Math.PI / 2;
  estopGrp.add(eStop);
  door.add(estopGrp);
  regPart(partsMap, estopGrp, partMeta.CHG_EStop || {});

  grp.add(door);
  regPart(partsMap, door, partMeta.CHG_Door || {});

  // CHG_Cable (curved tube from side holster to EV charge port)
  const cableGrp = new THREE.Group();
  cableGrp.name = "CHG_Cable";
  const cablePts = [
    new THREE.Vector3(0.48, 1.08, 0.12),
    new THREE.Vector3(0.85, 0.55, 0.22),
    new THREE.Vector3(1.32, 0.48, 0.18),
    new THREE.Vector3(1.75, 0.85, 0.10),
  ];
  const cableMesh = new THREE.Mesh(
    new THREE.TubeGeometry(new THREE.CatmullRomCurve3(cablePts), 28, 0.024, 10, false),
    mats.rubber
  );
  cableMesh.castShadow = true;
  cableGrp.add(cableMesh);
  grp.add(cableGrp);
  regPart(partsMap, cableGrp, partMeta.CHG_Cable || {});

  // Recognisable EV Silhouette (ExtrudeGeometry side profile + wheel arches + glass + lights + charge port flap)
  const evGrp = new THREE.Group();
  evGrp.name = "EV_Body";
  evGrp.position.set(2.65, 0, 0);

  const evShape = new THREE.Shape();
  evShape.moveTo(-1.95, 0.22);
  evShape.lineTo(-1.95, 0.65); // Front bumper
  evShape.lineTo(-1.72, 0.78); // Hood start
  evShape.lineTo(-0.85, 0.86); // Windshield base
  evShape.lineTo(-0.25, 1.38); // Roof front
  evShape.lineTo(0.85, 1.38);  // Roof rear
  evShape.lineTo(1.75, 0.92);  // Fastback hatch
  evShape.lineTo(1.95, 0.62);  // Rear bumper
  evShape.lineTo(1.95, 0.22);
  evShape.closePath();

  const evGeo = new THREE.ExtrudeGeometry(evShape, {
    depth: 1.66,
    bevelEnabled: true,
    bevelThickness: 0.08,
    bevelSize: 0.06,
    bevelSegments: 3,
  });
  evGeo.center();
  const evMesh = new THREE.Mesh(evGeo, mats.evPaint);
  // Rotate so length is along Z (aligned with charger bay)
  evMesh.rotation.y = Math.PI / 2;
  evMesh.position.y = 0.84;
  evMesh.castShadow = true;
  evMesh.receiveShadow = true;
  evGrp.add(evMesh);

  // Smoked glass cabin band & headlights
  const glass = new THREE.Mesh(new RoundedBoxGeometry(1.52, 0.36, 1.80, 3, 0.04), mats.smokedGlass);
  glass.position.set(0, 1.12, 0.15);
  evGrp.add(glass);

  const headL = new THREE.Mesh(new RoundedBoxGeometry(0.28, 0.08, 0.06, 2, 0.02), mats.aiCyan);
  headL.position.set(-0.60, 0.62, -1.96);
  const headR = headL.clone();
  headR.position.x = 0.60;
  evGrp.add(headL, headR);

  // Charge port flap on left fender (#21 EV_ChargePort)
  const portGrp = new THREE.Group();
  portGrp.name = "EV_ChargePort";
  portGrp.position.set(2.65 - 0.92, 0.85, 0.10);
  portGrp.add(new THREE.Mesh(new RoundedBoxGeometry(0.05, 0.18, 0.18, 2, 0.01), mats.greenAccent));
  grp.add(portGrp);
  regPart(partsMap, portGrp, partMeta.EV_ChargePort || {});

  // 4 Wheels
  const wheelCoords = [
    [-0.86, 0.32, -1.18],
    [0.86, 0.32, -1.18],
    [-0.86, 0.32, 1.18],
    [0.86, 0.32, 1.18],
  ];
  wheelCoords.forEach(([wx, wy, wz]) => {
    const tyre = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.32, 0.22, 24), mats.rubber);
    tyre.rotation.z = Math.PI / 2;
    tyre.position.set(wx, wy, wz);
    tyre.castShadow = true;
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(0.19, 0.19, 0.23, 16), mats.brushedMetal);
    rim.rotation.z = Math.PI / 2;
    rim.position.set(wx, wy, wz);
    evGrp.add(tyre, rim);
  });

  grp.add(evGrp);
  regPart(partsMap, evGrp, partMeta.EV_Body || {});

  // EV_BatteryPack + live SoC bar
  const battGrp = new THREE.Group();
  battGrp.name = "EV_BatteryPack";
  battGrp.position.set(2.65, 0.22, 0);
  battGrp.add(new THREE.Mesh(new RoundedBoxGeometry(1.30, 0.12, 2.20, 3, 0.02), mats.darkMetal));
  const socMat = new THREE.MeshBasicMaterial({ color: 0x22c55e });
  const socBar = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.10, 1.80), socMat);
  socBar.position.set(-0.68, 0.02, 0);
  battGrp.add(socBar);
  grp.add(battGrp);
  regPart(partsMap, battGrp, partMeta.EV_BatteryPack || {});

  // GRID_Transformer + GRID_Pole
  const gridGrp = new THREE.Group();
  gridGrp.name = "GRID_Transformer";
  gridGrp.position.set(-2.35, 0, -0.2);
  const txTank = new THREE.Mesh(new RoundedBoxGeometry(0.92, 1.12, 0.92, 3, 0.02), mats.brushedMetal);
  txTank.position.y = 0.56;
  txTank.castShadow = true;
  gridGrp.add(txTank);
  for (let bx of [-0.24, 0, 0.24]) {
    const bush = new THREE.Mesh(new THREE.CylinderGeometry(0.038, 0.055, 0.24, 14), mats.whiteCoat);
    bush.position.set(bx, 1.24, 0);
    gridGrp.add(bush);
  }
  const poleMat = mats.darkMetal.clone();
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.15, 3.2, 16), poleMat);
  pole.position.set(-0.85, 1.6, -0.5);
  pole.castShadow = true;
  gridGrp.add(pole);
  grp.add(gridGrp);
  regPart(partsMap, gridGrp, partMeta.GRID_Transformer || {});

  // Contact Shadows on ground
  const addShadow = (x, z, sx, sz) => {
    const sm = new THREE.Mesh(
      new THREE.PlaneGeometry(sx, sz),
      new THREE.MeshBasicMaterial({ map: mats.shadowTex, transparent: true, depthWrite: false })
    );
    sm.rotation.x = -Math.PI / 2;
    sm.position.set(x, 0.008, z);
    grp.add(sm);
  };
  addShadow(0, 0, 2.1, 1.8);
  addShadow(2.65, 0, 3.4, 5.2);
  addShadow(-2.35, -0.2, 2.2, 2.2);

  // Cable current flow pulses
  const cableCurve = new THREE.CatmullRomCurve3(cablePts);
  const cablePulses = new THREE.InstancedMesh(
    new THREE.SphereGeometry(0.032, 8, 8),
    new THREE.MeshBasicMaterial({ color: 0x15803d }),
    16
  );
  grp.add(cablePulses);
  const cDummy = new THREE.Object3D();
  let cPhase = 0;

  return {
    update(dt, { insideMode, xray, current, gridPu, decision, socProgress }) {
      // Smoothly swing door open & slide side panel off in Inside View
      const targetDoorAngle = insideMode ? -Math.PI * 0.58 : 0;
      door.rotation.y += (targetDoorAngle - door.rotation.y) * Math.min(1, dt * 6);

      const targetSideX = insideMode ? 1.15 : 0.43;
      sidePanel.position.x += (targetSideX - sidePanel.position.x) * Math.min(1, dt * 6);

      // Ghost shell / X-ray at 12% opacity with depthWrite=false and renderOrder to prevent sorting artefacts
      const ghost = insideMode || xray;
      [shellMat, sideMat, doorMat].forEach((m) => {
        m.transparent = ghost;
        m.opacity = ghost ? 0.12 : 1.0;
        m.depthWrite = !ghost;
      });
      shell.renderOrder = ghost ? 2 : 0;
      sidePanel.renderOrder = ghost ? 2 : 0;

      // Status LED bar
      statusLedMat.color.setHex(decision === "APPROVE" ? 0x22c55e : 0xd97706);

      // Battery SoC bar
      socBar.scale.z = Math.max(0.2, Math.min(1.0, 0.35 + socProgress * 0.6));

      // Grid sag indicator on pole
      pole.scale.y = Math.max(0.7, gridPu);
      poleMat.color.setHex(gridPu < 0.95 ? 0xd97706 : 0x334155);

      // Cable flow pulses
      const iAbs = Math.abs(current);
      cPhase = (cPhase + dt * (0.35 + iAbs * 0.04) * (current >= 0 ? 1 : -1) + 1.0) % 1.0;
      for (let i = 0; i < 16; i++) {
        const pt = cableCurve.getPointAt((i / 16 + cPhase) % 1.0);
        cDummy.position.copy(pt);
        cDummy.updateMatrix();
        cablePulses.setMatrixAt(i, cDummy.matrix);
      }
      cablePulses.instanceMatrix.needsUpdate = true;
    },
  };
}
