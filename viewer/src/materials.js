import * as THREE from "three";

export function makePCBTexture() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#0F5132";
  ctx.fillRect(0, 0, 256, 256);
  ctx.strokeStyle = "#22C55E";
  ctx.lineWidth = 2;
  for (let i = 16; i < 240; i += 24) {
    ctx.beginPath();
    ctx.moveTo(16, i);
    ctx.lineTo(120, i);
    ctx.lineTo(148, i + 12);
    ctx.lineTo(240, i + 12);
    ctx.stroke();
  }
  ctx.fillStyle = "#D4AF37";
  for (let x = 24; x < 240; x += 32) {
    ctx.fillRect(x, 20, 6, 6);
    ctx.fillRect(x, 228, 6, 6);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function makeLabelPlateTexture(title, subtitle) {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 96;
  const ctx = c.getContext("2d");
  ctx.fillStyle = "#FFFFFF";
  ctx.fillRect(0, 0, 256, 96);
  ctx.strokeStyle = "#15803D";
  ctx.lineWidth = 4;
  ctx.strokeRect(4, 4, 248, 88);
  ctx.fillStyle = "#0B2B1A";
  ctx.font = "bold 22px sans-serif";
  ctx.fillText(title, 18, 42);
  ctx.fillStyle = "#4B6B58";
  ctx.font = "16px monospace";
  ctx.fillText(subtitle, 18, 72);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function makeContactShadowTexture() {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const ctx = c.getContext("2d");
  const grad = ctx.createRadialGradient(128, 128, 10, 128, 128, 124);
  grad.addColorStop(0, "rgba(11, 43, 26, 0.24)");
  grad.addColorStop(0.65, "rgba(11, 43, 26, 0.08)");
  grad.addColorStop(1, "rgba(11, 43, 26, 0.0)");
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, 256, 256);
  return new THREE.CanvasTexture(c);
}

export function createSharedMaterials() {
  const pcbTex = makePCBTexture();
  const shadowTex = makeContactShadowTexture();
  return {
    pcbTex,
    shadowTex,
    whiteCoat: new THREE.MeshStandardMaterial({ color: 0xf8faf8, roughness: 0.36, metalness: 0.05 }),
    brushedMetal: new THREE.MeshStandardMaterial({ color: 0xb8c4cc, roughness: 0.30, metalness: 0.85 }),
    darkMetal: new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.45, metalness: 0.65 }),
    copper: new THREE.MeshStandardMaterial({ color: 0xc77d3a, roughness: 0.22, metalness: 0.94 }),
    greenAccent: new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.35, metalness: 0.12 }),
    greenLight: new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.35, metalness: 0.10 }),
    aiCyan: new THREE.MeshStandardMaterial({ color: 0x0891b2, roughness: 0.35, metalness: 0.15 }),
    pcb: new THREE.MeshStandardMaterial({ map: pcbTex, roughness: 0.42, metalness: 0.15 }),
    rubber: new THREE.MeshStandardMaterial({ color: 0x1e2421, roughness: 0.78, metalness: 0.0 }),
    smokedGlass: new THREE.MeshStandardMaterial({ color: 0x0f1714, roughness: 0.08, metalness: 0.12, transparent: true, opacity: 0.88 }),
    evPaint: new THREE.MeshStandardMaterial({ color: 0xe6f0ea, roughness: 0.24, metalness: 0.32 }),
    redAlert: new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.32, metalness: 0.10 }),
  };
}
