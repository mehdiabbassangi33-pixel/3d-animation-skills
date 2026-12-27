import * as THREE from 'three';
import { makeHuman } from './human.js';
import { glowSprite, sparks, streak, rippleOverlay } from './props.js';
import { rng } from './textures.js';
import { kf, lerp, smooth, easeOut, easeIn, easeInOut, range, clamp, V, cam, place, shake, ikArm } from './anim.js';

// "What if you dropped a bowling ball off a skyscraper?" — a Zach D. Films-style short.
// Script timings come from audio/lines.json (per-sentence voice lines, gaps like the kit's Kokoro writer).

export const DURATION = 26.68;

export const CAPTIONS = [
  [0.00, 'What if you'], [0.49, 'dropped a bowling'], [1.31, 'ball off a'], [1.80, 'skyscraper?'],
  [2.67, 'Some people think'], [3.56, 'it would smash'], [4.45, 'straight through the'], [5.34, 'street'],
  [5.82, 'But gravity never'], [7.16, 'stops pulling'], [7.83, 'so it keeps'], [8.50, 'speeding up'],
  [9.35, 'Air barely slows'], [10.77, 'it'], [11.06, 'because the ball'], [12.20, 'is small'],
  [12.77, 'heavy'], [13.34, 'and dense'],
  [14.09, 'From three hundred'], [14.86, 'metres up'], [15.44, 'it could hit'], [16.01, 'the ground at'],
  [16.59, 'over two hundred'], [17.55, 'kilometres an hour'],
  [18.88, 'That is enough'], [19.80, 'to crack the'], [20.48, 'pavement'], [21.17, 'and crush a'],
  [21.85, 'car roof like'], [22.54, 'a tin can'],
  [23.40, 'But no'], [23.87, 'it is not'], [24.56, 'going to tunnel'], [25.49, 'through the Earth', 26.48],
];
export const FADES = [[5.62, 5.80, 5.92, 6.08]];

// ---------- helpers ----------
function idle(t, k = 1) { return Math.sin(t * 1.6) * 0.012 * k; }
const STAND = {
  lSh: [0.05, 0, 0.16], rSh: [0.05, 0, -0.16], lEl: [-0.25, 0, 0], rEl: [-0.25, 0, 0],
  lHip: [0, 0, 0.07], rHip: [0, 0, -0.07], lAn: [0, 0, -0.07], rAn: [0, 0, 0.07],
};
function standPose(h, t, extra = {}) {
  const p = { ...STAND, ...extra };
  p.chest = [idle(t) + (extra.chest?.[0] || 0), extra.chest?.[1] || 0, extra.chest?.[2] || 0];
  h.setPose(p);
}
function hiVis(man) {
  const m = man.armor.plate.material.clone();
  m.color.set(0xe8760c); m.metalness = 0.05; m.roughness = 0.75; m.map = null; m.roughnessMap = null; m.clearcoat = 0;
  man.armor.plate.material = m;
}
const box = (w, h, d, mat, p = [0, 0, 0], r = [0, 0, 0]) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(...p); m.rotation.set(...r);
  m.castShadow = true; m.receiveShadow = true;
  return m;
};
function canvasTex(w, h, draw, repeat = [1, 1]) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  return t;
}
let _winTex, _concTex, _paveTex, _ballTex, _beachTex;
function windowMat(rx, ry) {
  if (!_winTex) {
    _winTex = canvasTex(512, 512, (g, W, H) => {
      const r = rng(31);
      g.fillStyle = '#93a0ae'; g.fillRect(0, 0, W, H);
      for (let i = 0; i < 500; i++) { g.fillStyle = `rgba(${90 + r() * 60},${100 + r() * 60},${115 + r() * 60},0.18)`; g.fillRect(r() * W, r() * H, 3 + r() * 22, 3 + r() * 22); }
      const cols = 4, rows = 5, ww = W / cols, hh = H / rows;
      for (let x = 0; x < cols; x++) for (let y = 0; y < rows; y++) {
        g.fillStyle = '#28384a'; g.fillRect(x * ww + 9, y * hh + 10, ww - 18, hh - 20);
        g.fillStyle = 'rgba(190,220,245,0.55)';
        g.beginPath();
        g.moveTo(x * ww + 12, y * hh + hh - 14); g.lineTo(x * ww + ww * 0.45, y * hh + 12); g.lineTo(x * ww + ww * 0.62, y * hh + 12); g.lineTo(x * ww + 22, y * hh + hh - 14);
        g.closePath(); g.fill();
        g.fillStyle = 'rgba(255,255,255,0.12)'; g.fillRect(x * ww + 9, y * hh + 10, ww - 18, 5);
      }
    });
  }
  const t = _winTex.clone(); t.needsUpdate = true; t.repeat.set(rx, ry);
  return new THREE.MeshStandardMaterial({ map: t, roughness: 0.85, metalness: 0.05 });
}
function concreteMat(rx = 3, ry = 3, base = '#a8adb3') {
  if (!_concTex) {
    _concTex = canvasTex(512, 512, (g, W, H) => {
      const r = rng(17);
      g.fillStyle = base; g.fillRect(0, 0, W, H);
      for (let i = 0; i < 900; i++) { const v = 140 + r() * 70; g.fillStyle = `rgba(${v},${v},${v + 6},${0.12 + r() * 0.2})`; g.fillRect(r() * W, r() * H, 2 + r() * 18, 2 + r() * 18); }
      for (let i = 0; i < 60; i++) { g.strokeStyle = `rgba(70,72,78,${0.1 + r() * 0.16})`; g.lineWidth = 1; g.beginPath(); const x = r() * W, y = r() * H; g.moveTo(x, y); g.lineTo(x + (r() - 0.5) * 70, y + (r() - 0.5) * 70); g.stroke(); }
    });
  }
  const t = _concTex.clone(); t.needsUpdate = true; t.repeat.set(rx, ry);
  return new THREE.MeshStandardMaterial({ map: t, roughness: 0.95 });
}
function pavementMat(rx = 4, ry = 3) {
  if (!_paveTex) {
    _paveTex = canvasTex(512, 512, (g, W, H) => {
      const r = rng(23);
      g.fillStyle = '#9ea3a8'; g.fillRect(0, 0, W, H);
      for (let i = 0; i < 1100; i++) { const v = 130 + r() * 80; g.fillStyle = `rgba(${v},${v},${v + 4},${0.14 + r() * 0.2})`; g.fillRect(r() * W, r() * H, 2 + r() * 14, 2 + r() * 14); }
      g.strokeStyle = 'rgba(66,68,72,0.85)'; g.lineWidth = 5;
      g.strokeRect(0, 0, W, H); g.beginPath(); g.moveTo(W / 2, 0); g.lineTo(W / 2, H); g.moveTo(0, H / 2); g.lineTo(W, H / 2); g.stroke();
    });
  }
  const t = _paveTex.clone(); t.needsUpdate = true; t.repeat.set(rx, ry);
  return new THREE.MeshStandardMaterial({ map: t, roughness: 0.95 });
}
const std = (color, rough = 0.7, metal = 0.1) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal });
const darkMat = std(0x17181c, 0.9, 0);

function building(w, h, d, rx, ry, pos) {
  const m = box(w, h, d, windowMat(rx, ry), pos);
  return m;
}
function bowlingBall(r = 0.2) {
  if (!_ballTex) {
    _ballTex = canvasTex(512, 256, (g, W, H) => {
      const rr = rng(41);
      g.fillStyle = '#2c1650'; g.fillRect(0, 0, W, H);
      for (let i = 0; i < 70; i++) {
        g.strokeStyle = ['rgba(126,60,200,0.5)', 'rgba(38,180,200,0.42)', 'rgba(210,90,200,0.34)', 'rgba(80,40,160,0.55)'][i % 4];
        g.lineWidth = 3 + rr() * 10;
        g.beginPath();
        const y = rr() * H;
        g.moveTo(-20, y);
        g.bezierCurveTo(W * 0.3, y + (rr() - 0.5) * 90, W * 0.7, y + (rr() - 0.5) * 90, W + 20, y + (rr() - 0.5) * 50);
        g.stroke();
      }
      for (let i = 0; i < 300; i++) { g.fillStyle = `rgba(255,255,255,${rr() * 0.12})`; g.fillRect(rr() * W, rr() * H, 2, 2); }
    });
  }
  const g = new THREE.Group();
  const mat = new THREE.MeshPhysicalMaterial({ map: _ballTex, roughness: 0.22, clearcoat: 1, clearcoatRoughness: 0.25 });
  const s = new THREE.Mesh(new THREE.SphereGeometry(r, 40, 28), mat);
  s.castShadow = true; s.receiveShadow = true; g.add(s);
  // three finger holes, clustered facing +z/up
  const holeMat = std(0x0a0a0c, 0.6, 0);
  const dirs = [V(0, 0.25, 1), V(0.22, 0.05, 1), V(-0.2, -0.05, 1)];
  for (const d of dirs) {
    const dn = d.clone().normalize();
    const h = new THREE.Mesh(new THREE.SphereGeometry(r * 0.145, 16, 12), holeMat);
    h.position.copy(dn.clone().multiplyScalar(r * 0.985));
    h.scale.set(1, 1, 0.18);
    h.lookAt(dn.clone().multiplyScalar(2));
    g.add(h);
  }
  g.userData.r = r;
  return g;
}
function beachBall(r = 0.32) {
  if (!_beachTex) {
    _beachTex = canvasTex(512, 256, (g, W, H) => {
      const cols = ['#e5322d', '#ffffff', '#f7c948', '#ffffff', '#2563eb', '#ffffff'];
      const w = W / cols.length;
      cols.forEach((c, i) => { g.fillStyle = c; g.fillRect(i * w, 0, w + 1, H); });
      g.fillStyle = '#ffffff'; g.beginPath(); g.ellipse(W / 2, 18, 34, 14, 0, 0, 7); g.fill();
    });
  }
  const g = new THREE.Group();
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, 36, 24), new THREE.MeshStandardMaterial({ map: _beachTex, roughness: 0.35 }));
  m.castShadow = true; g.add(m);
  return g;
}
function car(bodyColor = 0xc23b2e) {
  const g = new THREE.Group();
  const body = std(bodyColor, 0.35, 0.55);
  const glass = new THREE.MeshPhysicalMaterial({ color: 0x9fd4e8, roughness: 0.12, metalness: 0.1, clearcoat: 1 });
  const trim = std(0x22242a, 0.6, 0.4);
  g.add(box(2.3, 0.42, 0.95, body, [0, 0.47, 0]));
  g.add(box(2.36, 0.14, 0.98, body, [0, 0.3, 0]));
  g.add(box(0.5, 0.1, 0.9, body, [1.02, 0.68, 0], [0, 0, -0.28])); // hood slope
  g.add(box(0.45, 0.1, 0.9, body, [-1.03, 0.68, 0], [0, 0, 0.22])); // trunk slope
  g.add(box(2.32, 0.09, 0.97, trim, [0, 0.2, 0]));
  // cabin (origin at its base so denting = scale.y squash)
  const cabin = new THREE.Group(); cabin.position.y = 0.66; g.add(cabin);
  const glassBox = box(1.3, 0.46, 0.88, glass, [-0.08, 0.25, 0]); cabin.add(glassBox);
  const roof = box(1.38, 0.09, 0.94, body, [-0.08, 0.52, 0]); cabin.add(roof);
  for (const sx of [-0.68, 0.52]) for (const sz of [-0.42, 0.42]) cabin.add(box(0.09, 0.5, 0.09, body, [sx, 0.25, sz]));
  for (const sz of [-0.445, 0.445]) cabin.add(box(0.08, 0.46, 0.03, body, [-0.08, 0.25, sz]));
  g.userData.cabin = cabin; g.userData.roof = roof;
  // lights, grille, plates
  for (const sz of [-0.3, 0.3]) {
    const hl = new THREE.Mesh(new THREE.SphereGeometry(0.07, 14, 10), new THREE.MeshStandardMaterial({ color: 0xfff2b0, emissive: 0x776622, roughness: 0.3 }));
    hl.position.set(1.16, 0.52, sz); hl.scale.set(0.5, 1, 1); g.add(hl);
    const tl = box(0.04, 0.09, 0.16, std(0xa01818, 0.4), [-1.16, 0.52, sz]); g.add(tl);
  }
  g.add(box(0.05, 0.14, 0.44, trim, [1.15, 0.34, 0]));
  g.add(box(0.02, 0.12, 0.3, std(0xf2f2f2, 0.5), [1.19, 0.44, 0]));
  // door outlines (camera side +z)
  for (const dx of [-0.35, 0.35]) g.add(box(0.02, 0.34, 0.02, trim, [dx, 0.48, 0.485]));
  g.add(box(0.72, 0.02, 0.02, trim, [0, 0.64, 0.485]));
  // wheels
  const tyre = std(0x141519, 0.9, 0), hub = std(0xb9bec6, 0.35, 0.8);
  for (const wx of [-0.8, 0.8]) for (const wz of [-0.47, 0.47]) {
    const w = new THREE.Group(); w.position.set(wx, 0.27, wz); g.add(w);
    const t = new THREE.Mesh(new THREE.CylinderGeometry(0.27, 0.27, 0.16, 24), tyre);
    t.rotation.x = Math.PI / 2; t.castShadow = true; w.add(t);
    const hb = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.18, 20), hub);
    hb.rotation.x = Math.PI / 2; w.add(hb);
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 0.2, 12), trim);
    cap.rotation.x = Math.PI / 2; w.add(cap);
  }
  return g;
}
function chunks(count, origin, seed, mat, spread = 1, size = 0.07) {
  const r = rng(seed);
  const g = new THREE.Group(); g.position.copy(origin);
  const items = [];
  for (let i = 0; i < count; i++) {
    const s = size * (0.5 + r());
    const m = box(s, s * 0.7, s * 0.85, mat, [0, 0, 0]);
    const a = r() * Math.PI * 2, up = 0.6 + r() * 1.6;
    items.push({ m, vx: Math.cos(a) * (0.3 + r() * 1.1) * spread, vy: up * spread, vz: Math.sin(a) * (0.3 + r() * 1.1) * spread, spin: (r() - 0.5) * 14, ph: r() * 6 });
    g.add(m);
  }
  scene_add_chunks(g);
  function scene_add_chunks(o) { o.userData.update = (dt) => { for (const it of items) { if (dt < 0) { it.m.visible = false; continue; } it.m.visible = true; it.m.position.set(it.vx * dt, it.vy * dt - 2.4 * dt * dt, it.vz * dt); it.m.rotation.set(it.spin * dt + it.ph, it.ph, it.spin * 0.7 * dt); } }; }
  return g;
}
function puffs(origin, n = 5, seed = 5, color = 0xd8cfc0) {
  const r = rng(seed);
  const g = new THREE.Group(); g.position.copy(origin);
  const items = [];
  for (let i = 0; i < n; i++) {
    const s = glowSprite(color, 0.1);
    s.material.opacity = 0;
    const a = (i / n) * Math.PI * 2 + r() * 0.6;
    items.push({ s, dx: Math.cos(a) * 0.16, dz: Math.sin(a) * 0.16, sc: 0.14 + r() * 0.22 });
    g.add(s);
  }
  g.userData.update = (dt, dur = 0.9) => {
    for (const it of items) {
      if (dt < 0 || dt > dur) { it.s.material.opacity = 0; continue; }
      const k = dt / dur;
      it.s.position.set(it.dx * (0.4 + k), 0.05 + k * 0.22, it.dz * (0.4 + k));
      it.s.scale.setScalar(it.sc * (0.4 + k * 1.8));
      it.s.material.opacity = 0.4 * (1 - k) * smooth(range(dt, 0, 0.12));
    }
  };
  return g;
}
function windStreaks(count = 14, height = 2.4, seed = 7, radBase = 0.42, radVar = 0.5) {
  const r = rng(seed);
  const g = new THREE.Group();
  const items = [];
  for (let i = 0; i < count; i++) {
    const tr = streak(0xeaf4ff); g.add(tr);
    const a = r() * Math.PI * 2, rad = radBase + r() * radVar;
    items.push({ tr, x: Math.cos(a) * rad, z: Math.sin(a) * rad * 0.7, ph: r() * height });
  }
  g.userData.update = (t, cy, speed, len, op) => {
    for (const it of items) {
      const y = cy - height / 2 + ((it.ph + t * speed) % height);
      it.tr.set(V(it.x, y, it.z), V(it.x, y + len, it.z), 0.007, op);
    }
  };
  return g;
}
function groundSlab(w = 9, d = 6, mat = null) {
  const m = box(w, 0.35, d, mat || pavementMat(Math.round(w / 2), Math.round(d / 2)), [0, -0.175, 0]);
  m.castShadow = false;
  return m;
}

function craterDisc(r = 0.55, seed = 3) {
  const geo = new THREE.CircleGeometry(r, 26);
  const pos = geo.attributes.position;
  const rr = rng(seed);
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), d = Math.hypot(x, y);
    if (d > r * 0.2) { const k = 0.8 + rr() * 0.38; pos.setXY(i, x * k, y * k); }
  }
  geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, std(0x3f4247, 1, 0));
  m.rotation.x = -Math.PI / 2; m.receiveShadow = true; m.castShadow = false;
  return m;
}

// ============ SHOT 1: rooftop, man holds the ball over the edge ============
function shot1({ makeStage }) {
  const scene = makeStage({ shadowSize: 4, sunDir: [-3, 6, 4] });
  const conc = concreteMat(4, 3);
  const roof = box(4.1, 0.3, 6, conc, [-1.58, -0.15, 0]); roof.receiveShadow = true; scene.add(roof);
  const parapet = box(0.3, 0.62, 5.5, conc, [0.62, 0.31, 0]); scene.add(parapet);
  scene.add(box(0.44, 0.1, 5.6, concreteMat(1, 5, '#8f959c'), [0.62, 0.67, 0]));
  const face = building(1.8, 15, 9, 2, 10, [1.67, -7.5, 0]); scene.add(face); // tower face dropping away to the right
  const man = makeHuman('vest'); hiVis(man); man.root.position.set(-0.05, 0, 0); man.root.rotation.y = Math.PI / 2 - 0.22; scene.add(man.root);
  const ball = bowlingBall(0.17); scene.add(ball);
  // precompute release point from the held pose (pure function of t afterwards)
  const holdPose = () => standPose(man, 0, { rSh: [-1.05, 0, -0.3], rEl: [-0.35, 0, 0], neck: [0.3, 0, 0], head: [0.14, 0.08, 0] });
  holdPose(); man.root.updateMatrixWorld(true);
  const wrist = man.j.rWr.getWorldPosition(V(0, 0, 0));
  const fwd = V(Math.sin(Math.PI / 2 - 0.22), 0, Math.cos(Math.PI / 2 - 0.22));
  const relPos = wrist.clone().addScaledVector(fwd, 0.1); relPos.y -= 0.1;
  const REL = 2.12;
  const c = cam(40);
  return {
    scene, camera: c,
    update(t) {
      standPose(man, t, {
        rSh: [-1.05, 0, -0.3], rEl: [-0.35, 0, 0], neck: [0.3, 0, 0], head: [0.14, 0.08, 0],
        lSh: [0.05, 0, 0.3], lEl: [-0.7, 0, 0],
      });
      man.setMouth(0.35 * smooth(range(t, 1.4, 2.1)));
      if (t < REL) {
        ball.position.copy(relPos); ball.position.y += Math.sin(t * 2.1) * 0.004;
        ball.rotation.set(0.1, 0.3, 0);
      } else {
        const dt = t - REL;
        ball.position.copy(relPos);
        ball.position.y -= 2.4 * dt * dt;
        ball.position.x += 0.3 * dt;
        ball.rotation.set(0.1 + dt * 3.2, 0.3, dt * 1.1);
      }
      const k = easeInOut(range(t, 0, 2.6));
      const s = shake(t, 0.35);
      place(c, [lerp(0.55, 0.42, k) + s[0], lerp(1.85, 1.6, k) + s[1], lerp(3.6, 3.15, k)], [lerp(0.32, 0.42, k), lerp(1.1, 1.02, k), 0]);
      return { bloom: 0.3 };
    },
  };
}

// ============ SHOT 2: the misconception — smashing straight through the street ============n
function shot2({ makeStage }) {
  const scene = makeStage({ shadowSize: 4, sunDir: [-3, 6, 4] });
  const slab = groundSlab(9, 7); slab.position.z = -0.8; scene.add(slab);
  [[-2.8, 0.95], [-1.5, 1.35], [-0.1, 0.85], [1.3, 1.15], [2.7, 0.9]].forEach(([x, h], i) => {
    scene.add(building(0.95, h, 0.6, 1, Math.max(1, Math.round(h)), [x, h / 2 - 0.05, -3.8 - (i % 2) * 0.3]));
  });
  const hole = new THREE.Mesh(new THREE.CircleGeometry(0.36, 28), darkMat);
  hole.rotation.x = -Math.PI / 2; hole.position.y = 0.008; scene.add(hole);
  const pieces = [];
  const r = rng(9);
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2 + 0.3;
    const p = box(0.5, 0.09, 0.36, pavementMat(1, 1), [Math.cos(a) * 0.34, 0.045, Math.sin(a) * 0.34], [0, -a, 0]);
    pieces.push({ p, a, dx: Math.cos(a), dz: Math.sin(a), tilt: 0.25 + r() * 0.4 });
    scene.add(p);
  }
  const ball = bowlingBall(0.21); scene.add(ball);
  const trail = streak(0xfff2dd); scene.add(trail);
  const ch = chunks(10, V(0, 0.05, 0), 13, std(0x8b9096, 0.95), 0.8, 0.06); scene.add(ch);
  const pf = puffs(V(0, 0.05, 0), 6, 19, 0xcfc4ae); scene.add(pf);
  const sp = sparks(70, { speed: 1.5, spread: 1.3, gravity: -5, life: 0.7, size: 0.018, seed: 21, dir: V(0, 1, 0), color: [1, 0.8, 0.55] });
  sp.position.set(0, 0.08, 0); scene.add(sp);
  const c = cam(40);
  const TI = 1.5;
  return {
    scene, camera: c,
    update(t) {
      const p = range(t, 0.25, TI);
      let y = lerp(2.9, 0.17, p * p);
      if (t > TI) y = 0.17 - easeOut(range(t, TI, TI + 1.15)) * 0.6;
      ball.position.set(0, y, 0);
      ball.rotation.set(-(2.9 - y) * 1.6, 0.2, 0);
      if (t < TI && t > 0.35) trail.set(V(0, y + 0.22, 0), V(0, y + 0.22 + 0.5 + p * 0.9, 0), 0.006, 0.35 + p * 0.3);
      else trail.set(V(0, -10, 0), V(0, -9.9, 0), 0.001, 0);
      const k = easeOut(range(t, TI, TI + 0.9));
      hole.scale.setScalar(0.001 + k);
      for (const pc of pieces) {
        pc.p.position.set(pc.dx * (0.34 + 0.3 * k), 0.045 - 0.1 * k, pc.dz * (0.34 + 0.3 * k));
        pc.p.rotation.set(pc.tilt * k * Math.sin(pc.a), -pc.a, pc.tilt * k * Math.cos(pc.a));
      }
      ch.userData.update(t - TI);
      pf.userData.update(t - TI, 1.1);
      sp.update(t - TI);
      const ck = easeInOut(range(t, 0, 3.1));
      const shAmp = t > TI ? Math.exp(-(t - TI) * 2.2) * 1.6 : 0.15;
      const s = shake(t, shAmp, 4);
      place(c, [lerp(1.5, 1.35, ck) + s[0], lerp(1.35, 1.15, ck) + s[1], lerp(2.7, 2.45, ck)], [0, lerp(1.4, 0.18, ck), 0]);
      return { bloom: 0.35 };
    },
  };
}

// ============ SHOT 3: BUT — gravity keeps speeding it up ============
function shot3({ makeStage }) {
  const scene = makeStage({ shadowSize: 7, sunDir: [-3, 6, 4] });
  scene.add(building(11, 20, 1.6, 6, 13, [0, -1, -1.7]));
  scene.add(building(3, 20, 2.4, 2, 13, [3.9, -1, 2.0])); // near tower, right edge parallax
  const ball = bowlingBall(0.3); scene.add(ball);
  const ws = windStreaks(16, 3.2, 29); ws.position.set(-0.15, 0, 0); scene.add(ws);
  const c = cam(42);
  return {
    scene, camera: c,
    update(t) {
      const p = range(t, 0.2, 3.4);
      const y = lerp(3.0, -4.2, p * p);
      ball.position.set(-0.15, y, 0);
      ball.rotation.set(-(3.0 - y) * 0.5, 0.3, (3.0 - y) * 0.2);
      ws.userData.update(t, y, 1.5 + 5.5 * p, 0.3 + 0.7 * p, 0.22 + 0.38 * p);
      const camY = 3.0 - (3.0 - y) * 0.82 + 0.3;
      const s = shake(t, 0.3 + p * 0.7, 2);
      place(c, [0.8 + s[0], camY + s[1], 2.35], [-0.15, camY - 0.55, 0]);
      return { bloom: 0.3 };
    },
  };
}

// ============ SHOT 4: air barely slows it — beach ball comparison ============
function shot4({ makeStage }) {
  const scene = makeStage({ shadowSize: 6, sunDir: [-3, 6, 4] });
  scene.add(building(10, 14, 1.4, 5, 9, [0, -2, -1.9]));
  scene.add(box(5.5, 0.55, 1.0, concreteMat(5, 1), [0, 3.1, -0.95])); // roof ledge at top
  const bowl = bowlingBall(0.32); bowl.position.set(-0.55, 2.15, 0); scene.add(bowl);
  const beach = beachBall(0.34); beach.position.set(0.4, 2.15, 0.1); scene.add(beach);
  const ws = windStreaks(10, 2.2, 37, 0.4, 0.28); ws.position.set(-0.55, 2.15, 0); scene.add(ws);
  const c = cam(40);
  return {
    scene, camera: c,
    update(t) {
      const kick = easeInOut(range(t, 1.6, 2.7));
      const pf = range(t, 1.7, 3.9);
      const by = 2.15 - 6.2 * pf * pf;
      bowl.position.set(-0.55, by, 0);
      bowl.rotation.set(-(2.15 - by) * 1.1, 0.4, 0);
      const bk = easeOut(range(t, 1.7, 4.6));
      beach.position.set(0.4 + Math.sin(t * 1.25) * 0.12 * kick, 2.15 - 0.6 * bk + Math.sin(t * 2.1) * 0.055 * kick, 0.1);
      beach.rotation.set(Math.sin(t * 0.9) * 0.3, t * 0.45, Math.cos(t * 0.7) * 0.2);
      ws.position.y = by;
      ws.userData.update(t, 0, 3.2, 0.5, 0.3 * (1 - pf * 0.8));
      const cp = V(lerp(-0.15, 0.2, kick), lerp(2.3, 1.8, kick), lerp(2.2, 4.1, kick));
      const lk = V(lerp(-0.55, -0.02, kick), lerp(2.15, 1.5, kick), 0);
      const s = shake(t, 0.25, 6);
      place(c, [cp.x + s[0], cp.y + s[1], cp.z], [lk.x, lk.y, lk.z]);
      return { bloom: 0.3 };
    },
  };
}

// ============ SHOT 5: three hundred metres up — ground rushing closer ============
function shot5({ makeStage }) {
  const scene = makeStage({ shadowSize: 8, sunDir: [-3, 6, 4] });
  const far = building(3, 18, 3, 2, 11, [-2.9, -2, -0.6]); scene.add(far);
  scene.add(building(7, 13, 1.5, 4, 8, [2.8, -4.5, -4.6]));
  const gnd = groundSlab(18, 13, pavementMat(8, 6)); gnd.position.set(0, -6.2, 1); scene.add(gnd);
  const tiny = car(0xc23b2e); tiny.scale.setScalar(0.55); tiny.position.set(1.9, -6.2, -0.6); tiny.rotation.y = 0.4; scene.add(tiny);
  const ball = bowlingBall(0.3); scene.add(ball);
  const ws = windStreaks(10, 3.4, 43); scene.add(ws);
  const c = cam(44);
  return {
    scene, camera: c,
    update(t) {
      const p = range(t, 0.1, 2.45);
      const y = lerp(3.4, -3.0, p * p);
      ball.position.set(0, y, 0);
      ball.rotation.set(-(3.4 - y) * 0.45, 0.25, (3.4 - y) * 0.18);
      ws.position.set(0, y, 0);
      ws.userData.update(t, 0, 2 + 6 * p, 0.35 + 0.6 * p, 0);
      const s = shake(t, 0.3 + p * 0.8, 8);
      place(c, [0.9 + s[0], y + 0.95 + s[1], 2.1], [0, y - 0.5, -0.25]);
      return { bloom: 0.3 };
    },
  };
}

// ============ SHOT 6: over two hundred kilometres an hour ============
function shot6({ makeStage }) {
  const scene = makeStage({ shadowSize: 6, sunDir: [-3, 6, 4] });
  scene.add(building(10, 12, 1.5, 5, 8, [0, 2, -2.6]));
  const slab = groundSlab(9, 6); scene.add(slab);
  const ball = bowlingBall(0.3); scene.add(ball);
  const trail = streak(0xfff2dd); scene.add(trail);
  const c = cam(42);
  return {
    scene, camera: c,
    update(t) {
      const p = range(t, 0.05, 2.16);
      const y = lerp(3.5, 0.3, p * p);
      ball.position.set(-0.2, y, 0);
      ball.rotation.set(-(3.5 - y) * 0.45, 0.3, 0.15);
      trail.set(V(-0.2, y + 0.32, 0), V(-0.2, y + 0.32 + 0.3 + p * 0.45, 0), 0.02, 0);
      const s = shake(t, 0.2 + p * 0.9, 3);
      place(c, [1.35 + s[0], y * 0.52 + 0.85 + s[1], 2.35], [-0.2, y - 0.38, 0]);
      return { bloom: 0.4 };
    },
  };
}

// ============ SHOT 7: slow-motion pavement impact (replay), red ripple ============
function shot7({ makeStage }) {
  const scene = makeStage({ shadowSize: 4, sunDir: [-3, 6, 4] });
  const slab = groundSlab(7, 4.5); scene.add(slab);
  const crater = craterDisc(0.55, 91); crater.position.y = 0.006; scene.add(crater);
  const cracks = [];
  const r = rng(53);
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2 + r() * 0.5;
    const len = 0.22 + r() * 0.25;
    const grp = new THREE.Group(); grp.rotation.y = -a; grp.position.y = 0.01;
    const seg = box(len, 0.014, 0.018, std(0x6a6e75, 1, 0), [0.36 + len / 2, 0, 0]);
    seg.castShadow = false; grp.add(seg); scene.add(grp);
    cracks.push({ grp, delay: r() * 0.35 });
  }
  const rp = rippleOverlay(slab);
  const ball = bowlingBall(0.3); scene.add(ball);
  const ch = chunks(12, V(0, 0.1, 0), 59, std(0x8b9096, 0.95), 0.7, 0.055); scene.add(ch);
  const pf = puffs(V(0, 0.08, 0), 7, 61, 0xd6cbb2); scene.add(pf);
  const sp = sparks(80, { speed: 1.3, spread: 1.25, gravity: -4.2, life: 0.75, size: 0.016, seed: 67, dir: V(0, 1, 0), color: [1, 0.72, 0.42] });
  sp.position.set(0, 0.12, 0); scene.add(sp);
  const flash = glowSprite(0xffc080, 0.2); flash.position.set(0, 0.18, 0); scene.add(flash);
  const c = cam(38);
  const TI = 0.95;
  return {
    scene, camera: c,
    update(t) {
      const p = range(t, 0.05, TI);
      let y = lerp(2.3, 0.26, p * p);
      if (t > TI) y = 0.26 - easeOut(range(t, TI, TI + 0.7)) * 0.1;
      ball.position.set(0, y, 0);
      ball.rotation.set(-(2.3 - y) * 0.7, 0.2, 0);
      const dt = t - TI;
      const ckGrow = easeOut(range(t, TI, TI + 0.8));
      crater.scale.setScalar(Math.max(0.001, ckGrow));
      for (const cr of cracks) cr.grp.visible = false;
      const u = rp.material.uniforms;
      u.uCenter.value.set(0, 0.18, 0);
      u.uAmp.value = dt > 0 ? Math.min(1.15, dt * 7) * (1 - 0.35 * smooth(range(dt, 0.9, 1.7))) : 0;
      u.uRadius.value = dt > 0 ? 0.12 + easeOut(range(dt, 0, 1.1)) * 0.95 : 0;
      u.uRings.value = 260; u.uTime.value = t * 1.4; u.uSpot.value = 0.2; u.uSpotAmp.value = 1.5; u.uBlot.value = dt > 0 ? 0.3 * smooth(range(dt, 0, 0.5)) * (1 - smooth(range(dt, 1.2, 1.8))) : 0;
      ch.userData.update(dt);
      pf.userData.update(dt, 1.25);
      sp.update(dt);
      flash.material.opacity = dt > 0 ? Math.max(0, 0.75 - dt * 2.4) : 0;
      flash.scale.setScalar(0.16 + (dt > 0 ? dt * 0.3 : 0));
      const k = easeInOut(range(t, 0, 2.25));
      const shAmp = dt > 0 ? Math.exp(-dt * 2.6) * 1.7 : 0.12;
      const s = shake(t, shAmp, 9);
      place(c, [lerp(1.7, 1.55, k) + s[0], lerp(1.15, 1.05, k) + s[1], lerp(3.0, 2.75, k)], [0, lerp(0.95, 0.2, k), 0]);
      return { dof: { focus: 2.1, aperture: 0.0025, maxblur: 0.007 }, bloom: 0.5 };
    },
  };
}

// ============ SHOT 8: crush a car roof like a tin can ============
function shot8({ makeStage }) {
  const scene = makeStage({ shadowSize: 5, sunDir: [-3, 6, 4] });
  scene.add(building(11, 11, 1.5, 6, 7, [0, 2.5, -3.4]));
  const slab = groundSlab(10, 6.5); scene.add(slab);
  const cr = car(0xc23b2e); cr.rotation.y = -0.35; scene.add(cr);
  const ball = bowlingBall(0.3); scene.add(ball);
  const pf = puffs(V(0.1, 1.05, 0.1), 6, 71, 0xd6cbb2); scene.add(pf);
  const sp = sparks(50, { speed: 0.9, spread: 1.4, gravity: -3.5, life: 0.55, size: 0.014, seed: 73, dir: V(0, 1, 0), color: [1, 0.75, 0.45] });
  sp.position.set(0.1, 1.15, 0.1); scene.add(sp);
  const trail = streak(0xfff2dd); scene.add(trail);
  const c = cam(42);
  const TI = 1.12;
  return {
    scene, camera: c,
    update(t) {
      const dent = easeOut(range(t, TI, TI + 0.38));
      const p = range(t, 0.08, TI);
      let y = lerp(3.0, 1.34, p * p);
      if (t > TI) y = 1.34 - 0.2 * dent;
      ball.position.set(0.12, y, 0.05);
      ball.rotation.set(-(3.0 - y) * 0.75, 0.3, 0.1);
      if (t < TI) trail.set(V(0.12, y + 0.32, 0.05), V(0.12, y + 0.32 + 0.4 + p * 1.1, 0.05), 0.007, 0.25 + p * 0.4);
      else trail.set(V(0, -10, 0), V(0, -9.9, 0), 0.001, 0);
      cr.userData.cabin.scale.y = 1 - 0.55 * dent;
      cr.userData.roof.rotation.z = 0.22 * dent;
      cr.userData.roof.position.x = -0.08 - 0.06 * dent;
      const dt = t - TI;
      cr.position.y = dt > 0 ? Math.sin(dt * 17) * 0.022 * Math.exp(-dt * 3) - 0.015 * dent : 0;
      cr.rotation.z = dt > 0 ? Math.sin(dt * 13) * 0.012 * Math.exp(-dt * 3) : 0;
      pf.userData.update(dt, 0.85);
      sp.update(dt);
      const k = easeInOut(range(t, 0, 2.2));
      const shAmp = dt > 0 ? Math.exp(-dt * 2.4) * 1.1 : 0.15;
      const s = shake(t, shAmp, 5);
      place(c, [lerp(2.7, 2.45, k) + s[0], lerp(2.25, 1.9, k) + s[1], lerp(4.7, 4.35, k)], [0, lerp(1.6, 0.92, k), 0]);
      return { bloom: 0.35 };
    },
  };
}

// ============ SHOT 9: payoff — cracked pavement, crushed car, no tunnel ============
function shot9({ makeStage }) {
  const scene = makeStage({ shadowSize: 7, sunDir: [-3, 6, 4] });
  scene.add(building(8, 13, 2, 4, 9, [-0.6, 4.2, -4.2]));
  scene.add(building(4, 10, 2, 2, 7, [4.2, 3, -3]));
  const slab = groundSlab(12, 8); scene.add(slab);
  // crater, left
  const crater = new THREE.Group(); crater.position.set(-0.78, 0, 0.45); scene.add(crater);
  const disc = craterDisc(0.58, 97); disc.position.y = 0.007; crater.add(disc);
  const r = rng(79);
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2 + r() * 0.5, len = 0.22 + r() * 0.25;
    const grp = new THREE.Group(); grp.rotation.y = -a; grp.position.y = 0.012;
    const seg = box(len, 0.014, 0.018, std(0x6a6e75, 1, 0), [0.36 + len / 2, 0, 0]); seg.castShadow = false; grp.add(seg); crater.add(grp);
  }
  const ball = bowlingBall(0.3); ball.position.set(-0.78, 0.17, 0.45); scene.add(ball);
  const pf = puffs(V(-0.78, 0.06, 0.45), 5, 83, 0xd6cbb2); scene.add(pf);
  // dented car, right
  const cr = car(0x2e62b8); cr.position.set(0.88, 0, -0.9); cr.rotation.y = 0.95; cr.userData.cabin.scale.y = 0.48; cr.userData.roof.rotation.z = 0.2; scene.add(cr);
  const ball2 = bowlingBall(0.28); ball2.position.set(0.84, 1.06, -0.82); ball2.rotation.set(0.4, 0.8, 0.2); scene.add(ball2);
  // pedestrian, jaw dropped, pointing at the crater
  const man = makeHuman('vest'); hiVis(man); man.root.rotation.y = -1.12; scene.add(man.root);
  const c = cam(46);
  return {
    scene, camera: c,
    update(t) {
      const bounce = Math.abs(Math.sin(t * 5.2)) * 0.05 * Math.exp(-t * 2.2);
      ball.position.y = 0.17 + bounce;
      ball.rotation.set(bounce * 6, 0.2, 0);
      pf.userData.update(t - 0.1, 1.4);
      const recoil = easeOut(range(t, 0.25, 1.2));
      man.root.position.set(-0.02 + 0.2 * recoil, 0, 0.55 + 0.12 * recoil);
      standPose(man, t + 4, {
        rSh: [-1.25, 0, -0.15], rEl: [-0.15, 0, 0],
        neck: [0.08, 0.5, 0], head: [0.05, 0.3, 0], chest: [-0.05 * recoil, 0, 0],
      });
      man.setMouth(0.85 * (0.75 + 0.25 * Math.sin(t * 7)) * smooth(range(t, 0.15, 0.6)));
      const k = easeInOut(range(t, 0, 3.2));
      const s = shake(t, 0.3, 11);
      place(c, [lerp(0.35, 0.65, k) + s[0], lerp(2.2, 2.9, k) + s[1], lerp(5.3, 6.5, k)], [0, lerp(0.92, 0.88, k), -0.3]);
      return { bloom: 0.3 };
    },
  };
}

export const SHOTS = [
  { start: 0.0, end: 2.67, build: shot1 },
  { start: 2.67, end: 5.82, build: shot2 },
  { start: 5.82, end: 9.35, build: shot3 },
  { start: 9.35, end: 14.09, build: shot4 },
  { start: 14.09, end: 16.65, build: shot5 },
  { start: 16.65, end: 18.88, build: shot6 },
  { start: 18.88, end: 21.17, build: shot7 },
  { start: 21.17, end: 23.40, build: shot8 },
  { start: 23.40, end: DURATION + 1, build: shot9 },
];
