// Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
// The 3D assistant: a white android in a support centre. The face is our own mix, built from the
// ICT-FaceKit parts (MIT licence, see web/vendor/LICENSES.txt); body, eyes and room are made here.
import * as T from "./vendor/three.module.min.js";

const TONES = { off: 0x8f7bd8, listening: 0x35d07f, hearing: 0x35d07f, thinking: 0xffb020, speaking: 0x5b8cff, muted: 0x9aa3b2 };

function canvas(w, h, draw) {
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  draw(c.getContext("2d"), w, h); return c;
}
function texture(w, h, draw) {
  const t = new T.CanvasTexture(canvas(w, h, draw));
  t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t;
}
function dice(seed) { return () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; }; }
const box = (w, h, d, m, x, y, z) => { const b = new T.Mesh(new T.BoxGeometry(w, h, d), m); b.position.set(x, y, z); return b; };

// ---------- the room ----------
function buildRoom() { // a support centre: an arc of screens with contacts, their links and the voice
  const room = new T.Scene(), rnd = dice(41), W = 900, H = 1200, blue = "#6fb7ff", mint = "#5fe3c0", violet = "#a894ff", warm = "#ffc27a";
  room.background = texture(16, 512, (g, w, h) => { const s = g.createLinearGradient(0, 0, 0, h); s.addColorStop(0, "#0d1a33"); s.addColorStop(0.55, "#24426f"); s.addColorStop(0.7, "#3a6296"); s.addColorStop(1, "#0e1a30"); g.fillStyle = s; g.fillRect(0, 0, w, h); });
  const pill = (g, x, y, w, h, c, r = h / 2) => { g.fillStyle = c; g.beginPath(); g.roundRect(x, y, w, h, r); g.fill(); };
  const face = (g, x, y, r, c) => { // a simple portrait sign
    g.save(); g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = c; g.globalAlpha = 0.28; g.fill(); g.globalAlpha = 1; g.lineWidth = r * 0.07; g.strokeStyle = c; g.stroke(); g.clip();
    g.fillStyle = c; g.beginPath(); g.arc(x, y - r * 0.18, r * 0.34, 0, 7); g.fill(); g.beginPath(); g.ellipse(x, y + r * 0.82, r * 0.62, r * 0.55, 0, 0, 7); g.fill(); g.restore();
  };
  const tick = (g, x, y, r, c) => { g.fillStyle = c; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); g.strokeStyle = "#0b1730"; g.lineWidth = r * 0.24; g.lineCap = g.lineJoin = "round"; g.beginPath(); g.moveTo(x - r * 0.42, y + r * 0.04); g.lineTo(x - r * 0.1, y + r * 0.36); g.lineTo(x + r * 0.46, y - r * 0.32); g.stroke(); };
  const grey = (a) => `rgba(190,214,255,${a})`;
  const card = (g, y, c, done) => { pill(g, 70, y, W - 140, 190, "rgba(120,165,235,.13)", 30); g.strokeStyle = grey(0.2); g.lineWidth = 3; g.stroke(); face(g, 172, y + 95, 56, c); pill(g, 262, y + 48, 300, 26, grey(0.8)); pill(g, 262, y + 92, 390, 16, grey(0.36)); pill(g, 262, y + 124, 240, 16, grey(0.24)); if (done) tick(g, W - 142, y + 95, 32, mint); else { g.strokeStyle = grey(0.4); g.lineWidth = 6; g.beginPath(); g.arc(W - 142, y + 95, 28, 0, 7); g.stroke(); } };
  const screens = [
    (g) => { // who knows whom
      const nodes = Array.from({ length: 13 }, (_, i) => [130 + (i % 3) * 310 + rnd() * 60, 150 + Math.floor(i / 3) * 225 + rnd() * 70]);
      g.strokeStyle = "rgba(125,175,255,.4)"; g.lineWidth = 4; nodes.forEach((a, i) => nodes.forEach((b, j) => { if (j > i && Math.hypot(a[0] - b[0], a[1] - b[1]) < 390) { g.beginPath(); g.moveTo(...a); g.lineTo(...b); g.stroke(); } }));
      nodes.forEach(([x, y], i) => { g.fillStyle = "#11233f"; const r = i % 4 ? 46 : 74; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); face(g, x, y, r, [blue, violet, mint, warm][i % 4]); });
    },
    (g) => { pill(g, 70, 80, 330, 34, grey(0.75)); pill(g, W - 230, 78, 160, 40, "rgba(95,227,192,.3)"); [blue, violet, warm, mint].forEach((c, i) => card(g, 176 + i * 232, c, i !== 2)); },
    (g) => { // calm dots behind the head
      for (let y = 60; y < H - 40; y += 46) for (let x = 50; x < W - 30; x += 46) { const d = Math.hypot((x - W / 2) / 420, (y - 520) / 480); g.fillStyle = `rgba(140,190,255,${0.05 + 0.24 * Math.max(0, Math.sin(d * 9) * (1.25 - d))})`; g.beginPath(); g.arc(x, y, 6, 0, 7); g.fill(); }
    },
    (g) => { // the voice and what was said
      for (let i = 0; i < 44; i++) { const t = i / 43, k = Math.sin(t * Math.PI) * (0.25 + 0.75 * Math.abs(Math.sin(i * 1.7) * Math.cos(i * 0.6))), bh = 24 + 270 * k; pill(g, 74 + i * 17.4, 270 - bh / 2, 9, bh, i < 27 ? mint : "rgba(111,183,255,.5)"); }
      [[70, 500, 470, blue], [W - 70 - 540, 660, 540, mint], [70, 820, 600, blue], [W - 70 - 330, 980, 330, mint]].forEach(([x, y, w, c]) => { pill(g, x, y, w, 118, c === mint ? "rgba(95,227,192,.2)" : "rgba(111,183,255,.2)", 34); pill(g, x + 40, y + 34, w - 120, 18, grey(0.7)); pill(g, x + 40, y + 68, (w - 80) * 0.55, 16, grey(0.36)); });
    },
    (g) => { // results of the day
      g.lineWidth = 40; g.lineCap = "round"; [[230, blue, 0.78], [165, violet, 0.6], [100, mint, 0.86]].forEach(([r, c, k]) => { g.strokeStyle = grey(0.12); g.beginPath(); g.arc(W / 2, 360, r, 0, 7); g.stroke(); g.strokeStyle = c; g.beginPath(); g.arc(W / 2, 360, r, -Math.PI / 2, -Math.PI / 2 + k * 2 * Math.PI); g.stroke(); });
      for (let i = 0; i < 9; i++) { const bh = 90 + 230 * Math.abs(Math.sin(i * 1.3 + 0.6)); pill(g, 96 + i * 81, 1090 - bh, 50, bh, i === 6 ? warm : "rgba(111,183,255,.6)", 14); }
    },
  ];
  const R = 250, wide = 84, high = wide * (H / W), step = 0.352, rim = new T.MeshBasicMaterial({ color: 0x0a1222 });
  screens.forEach((draw, i) => {
    const map = texture(W, H, (g) => { const s = g.createLinearGradient(0, 0, W * 0.4, H); s.addColorStop(0, "#2c5796"); s.addColorStop(1, "#1a3768"); g.fillStyle = s; g.fillRect(0, 0, W, H); draw(g); g.strokeStyle = "rgba(130,190,255,.75)"; g.lineWidth = 7; g.strokeRect(4, 4, W - 8, H - 8); });
    const a = (i - 2) * step, stand = new T.Group(); stand.position.set(Math.sin(a) * R, 10, 60 - Math.cos(a) * R); stand.rotation.y = -a;
    stand.add(box(wide + 4, high + 4, 3, rim, 0, 0, -2), new T.Mesh(new T.PlaneGeometry(wide, high), new T.MeshBasicMaterial({ map })));
    const mirror = new T.Mesh(new T.PlaneGeometry(wide, high), new T.MeshBasicMaterial({ map, transparent: true, opacity: 0.24, side: T.DoubleSide })); mirror.scale.y = -1; mirror.position.y = -high - 14; stand.add(mirror); // the polished floor
    room.add(stand);
  });
  for (const [r, y, tube, c] of [[120, 84, 1.6, 0xf3f8ff], [170, 92, 0.9, 0x9cc8ff]]) { const l = new T.Mesh(new T.TorusGeometry(r, tube, 10, 160).rotateX(Math.PI / 2), new T.MeshBasicMaterial({ color: c })); l.position.set(0, y, 20); room.add(l); } // light rings on the ceiling
  return room;
}
function buildReflections() { // soft boxes that the glossy shell reflects
  const s = new T.Scene(), lamp = (c, k, w, h, x, y, z) => {
    const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(k), side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m);
  };
  s.background = new T.Color(0x4b4660);
  lamp(0xffffff, 7, 5, 8, -8, 4, 6); lamp(0xffffff, 5, 9, 3, 0, 10, 3); lamp(0x8fb8ff, 5, 3, 9, 10, 0, -2); lamp(0xffc68a, 2.2, 3, 5, 9, 1, 7); lamp(0x86a0ff, 3, 3, 9, -10, 0, -4);
  lamp(0x17141f, 1, 30, 30, 0, -10, 0);
  return s;
}

// ---------- shapes ----------
function lathe(sections, bend, seg = 72, steps = 90) { // cross-sections [y, rx, rz, z] joined by a smooth surface
  const curve = (k) => new T.CatmullRomCurve3(sections.map((s, i) => new T.Vector3(i, s[k], 0)));
  const c = [0, 1, 2, 3].map(curve), pos = [], index = [];
  for (let i = 0; i <= steps; i++) {
    const [y, rx, rz, z] = c.map((x) => x.getPoint(i / steps).y);
    for (let j = 0; j <= seg; j++) {
      const a = (j / seg) * Math.PI * 2, p = [Math.sin(a) * rx, y, Math.cos(a) * rz + z];
      if (bend) bend(p); pos.push(...p);
      if (i < steps && j < seg) { const q = i * (seg + 1) + j, r = q + seg + 1; index.push(q, r, q + 1, r, r + 1, q + 1); }
    }
  }
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(pos, 3)); g.setIndex(index); g.computeVertexNormals(); return g;
}
function limb(from, to, sections, material) {
  const m = new T.Mesh(lathe(sections.map(([t, r]) => [-t * from.distanceTo(to), r, r, 0]), null, 40, 40), material);
  m.position.copy(from); m.quaternion.setFromUnitVectors(new T.Vector3(0, -1, 0), to.clone().sub(from).normalize()); return m;
}
function shell(color, more = {}) { return new T.MeshPhysicalMaterial({ color, roughness: 0.34, clearcoat: 1, clearcoatRoughness: 0.08, envMapIntensity: 0.75, ...more }); }
// Paints a drawing onto a surface from the front, in the coordinates of the resting shape.
function painted(material, map, [x, y, w, h], cut = "", after = "") {
  material.onBeforeCompile = (s) => {
    s.uniforms.paint = { value: map };
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute vec3 rest; varying vec3 vRest;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvRest = rest;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nuniform sampler2D paint; varying vec3 vRest;")
      .replace("#include <map_fragment>", `${cut}\nif (vRest.z > -40.0) diffuseColor.rgb *= texture2D(paint, (vRest.xy - vec2(${x.toFixed(2)}, ${y.toFixed(2)})) / vec2(${w.toFixed(2)}, ${h.toFixed(2)})).rgb;\n${after}`);
  };
  material.customProgramCacheKey = () => `paint${cut}`; // three.js would share one program otherwise
  return material;
}
function seam(g, path, width = 2.4) { // a groove: a dark line with a light edge
  g.lineCap = "round"; g.save(); g.translate(1.6, 1.6); g.strokeStyle = "rgba(255,255,255,.9)"; g.lineWidth = width; g.stroke(path); g.restore();
  g.strokeStyle = "rgba(64,56,84,.85)"; g.lineWidth = width; g.stroke(path);
}

function facePaint(marks) {
  const S = 1536, R = [-13, -11.5, 26, 26], X = (x) => ((x - R[0]) / R[2]) * S, Y = (y) => (1 - (y - R[1]) / R[3]) * S;
  const spline = (ids, dy = 0, shift = (p) => p) => { // a smooth line through face points
    const pts = new T.CatmullRomCurve3(ids.map((i) => shift(new T.Vector3(marks[i][0], marks[i][1] + dy, 0), i))).getPoints(40);
    return pts.map((p) => [X(p.x), Y(p.y)]);
  };
  const path = (pts, close) => { const p = new Path2D(); pts.forEach(([x, y], i) => (i ? p.lineTo(x, y) : p.moveTo(x, y))); if (close) p.closePath(); return p; };
  const free = (pts) => path(new T.CatmullRomCurve3(pts.map(([x, y]) => new T.Vector3(x, y, 0))).getPoints(60).map((p) => [X(p.x), Y(p.y)]));
  const map = texture(S, S, (g) => {
    g.fillStyle = "#fff"; g.fillRect(0, 0, S, S);
    const blur = (px, f) => { g.save(); g.filter = `blur(${px}px)`; f(); g.restore(); };
    const cx = marks[27][0];
    for (const side of [-1, 1]) { // soft colour on the cheeks and around the eyes
      const eye = side < 0 ? [36, 39] : [42, 45], ex = (marks[eye[0]][0] + marks[eye[1]][0]) / 2, ey = marks[eye[0]][1];
      const spot = (x, y, r, c) => { const s = g.createRadialGradient(X(x), Y(y), 0, X(x), Y(y), r); s.addColorStop(0, c); s.addColorStop(1, c.replace(/[\d.]+\)$/, "0)")); g.fillStyle = s; g.fillRect(X(x) - r, Y(y) - r, 2 * r, 2 * r); };
      spot(cx + side * 5.2, ey - 3.6, 260, "rgba(226,170,186,.16)"); spot(ex, ey + 0.5, 230, "rgba(128,120,150,.34)");
    }
    const lips = path([...spline([48, 49, 50, 51, 52, 53, 54]), ...spline([54, 55, 56, 57, 58, 59, 48])], true);
    blur(5, () => { g.fillStyle = "#d9a3ac"; g.fill(lips); g.strokeStyle = "#c88f9b"; g.lineWidth = 5; g.stroke(lips); });
    for (const [upper, lower, out] of [[[36, 37, 38, 39], [39, 40, 41, 36], -1], [[42, 43, 44, 45], [45, 46, 47, 42], 1]]) {
      const outer = out < 0 ? 36 : 45, wing = (p, i) => (i === outer ? p.set(p.x + out * 0.35, p.y + 0.3, 0) : p);
      blur(9, () => { g.strokeStyle = "rgba(96,88,120,.45)"; g.lineWidth = 34; g.lineCap = "round"; g.stroke(path(spline(upper, 0.3, wing))); });
      blur(1.5, () => { g.strokeStyle = "#1a1822"; g.lineWidth = 12; g.lineCap = "round"; g.stroke(path(spline(upper, 0.05, wing))); });
      blur(3, () => { g.strokeStyle = "rgba(80,74,100,.5)"; g.lineWidth = 7; g.stroke(path(spline(lower, -0.05))); });
    }
    for (const ids of [[17, 18, 19, 20, 21], [22, 23, 24, 25, 26]]) blur(3, () => { // thin brows, drawn like a line on plastic
      const p = spline(ids, 0.3), n = p.length, inner = ids[0] === 17 ? 1 : 0; g.lineCap = "round";
      for (let i = 1; i < n; i++) { const t = i / n, thick = inner ? t : 1 - t; g.strokeStyle = "rgba(104,96,124,.62)"; g.lineWidth = 5 + 12 * Math.min(1, thick * 1.6); g.beginPath(); g.moveTo(...p[i - 1]); g.lineTo(...p[i]); g.stroke(); }
    });
    seam(g, free([[-3.4, 12.6], [-3.6, 10.2], [-2.8, 9.3], [0, 9.1], [2.8, 9.3], [3.6, 10.2], [3.4, 12.6]])); // forehead plate
    for (const s of [-1, 1]) {
      seam(g, free([[s * 7.2, 0.6], [s * 6.5, -1.8], [s * 5.4, -4.6], [s * 3.7, -7.0], [s * 2.4, -8.2]]));
      seam(g, free([[s * 5.0, 8.6], [s * 6.2, 7.6], [s * 6.9, 5.8]]));
      g.fillStyle = "rgba(74,68,96,.9)"; for (const [x, y] of [[6.3, -3.2], [4.4, -6.9]]) { g.beginPath(); g.arc(X(s * x), Y(y), 5, 0, 7); g.fill(); }
    }
  });
  return [map, R];
}
function bodyPaint() {
  const S = 1536, R = [-30, -68, 60, 56], X = (x) => ((x - R[0]) / R[2]) * S, Y = (y) => (1 - (y - R[1]) / R[3]) * S;
  const line = (pts, close) => { const p = new Path2D(); new T.CatmullRomCurve3(pts.map(([x, y]) => new T.Vector3(x, y, 0)), close).getPoints(120).forEach((v, i) => (i ? p.lineTo(X(v.x), Y(v.y)) : p.moveTo(X(v.x), Y(v.y)))); return p; };
  return [texture(S, S, (g) => {
    g.fillStyle = "#fff"; g.fillRect(0, 0, S, S);
    const dark = (p) => { g.fillStyle = "#15121c"; g.fill(p); g.strokeStyle = "#5b5075"; g.lineWidth = 3; g.stroke(p); };
    dark(line([[-7.6, -14], [-6.2, -18.5], [0, -21.5], [6.2, -18.5], [7.6, -14], [0, -8]], true));
    const comb = (p, spots) => { // a dark net with small lights under it
      dark(p); g.save(); g.clip(p); g.strokeStyle = "rgba(150,160,190,.34)"; g.lineWidth = 2.2;
      for (let y = 0, row = 0; y < S; y += 21, row++) for (let x = (row % 2) * 12; x < S; x += 24) { g.beginPath(); for (let k = 0; k <= 6; k++) { const a = (k / 6) * Math.PI * 2 + Math.PI / 6; g.lineTo(x + Math.cos(a) * 12, y + Math.sin(a) * 12); } g.stroke(); }
      for (const [x, y, c] of spots) { const s = g.createRadialGradient(X(x), Y(y), 0, X(x), Y(y), 60); s.addColorStop(0, "#fff"); s.addColorStop(0.12, c); s.addColorStop(1, "rgba(0,0,0,0)"); g.fillStyle = s; g.fillRect(X(x) - 60, Y(y) - 60, 120, 120); }
      g.restore();
    };
    for (const s of [-1, 1]) {
      comb(line([[s * 3.2, -41.2], [s * 7.6, -41.8], [s * 8.2, -46], [s * 7.2, -51.5], [s * 3.4, -51.2], [s * 2.6, -46]], true), [[s * 5.2, -44.2, "#59d8ff"], [s * 6.2, -49.6, "#ffb14a"]]);
      dark(line([[s * 6.6, -22.6], [s * 11.2, -21.4], [s * 11.4, -22.8], [s * 7.2, -24.4]], true)); g.fillStyle = "#ffb14a"; for (let i = 0; i < 6; i++) g.fillRect(X(s * (7.4 + i * 0.6)) - 3, Y(-22.6 + i * 0.13), 6, 18);
      dark(line([[s * 17, -36], [s * 12.4, -38.5], [s * 9.4, -46], [s * 9, -53], [s * 11, -62], [s * 20, -68], [s * 24, -50]], true));
      seam(g, line([[s * 7.6, -18.5], [s * 11.5, -23], [s * 13.6, -29], [s * 13.2, -35.5]]), 3);
      seam(g, line([[s * 13.2, -35.5], [s * 8, -39.4], [s * 2.6, -38.2], [0, -36.6]]), 3);
      g.fillStyle = "#3b334c"; for (const [x, y] of [[9.6, -19], [14.4, -24], [7, -58]]) { g.beginPath(); g.arc(X(s * x), Y(y), 7, 0, 7); g.fill(); }
    }
    seam(g, line([[0, -29.5], [0, -36.6]]), 3); seam(g, line([[0, -36.6], [0, -50], [0, -66]]), 3);
    seam(g, line([[-9.2, -53], [0, -55], [9.2, -53]]), 3);
  }), R];
}

async function loadHead(url) {
  const get = async () => { const answer = await fetch(url); if (!answer.ok) throw new Error("no head"); return answer.arrayBuffer(); };
  const raw = await get().catch(get), size = new DataView(raw).getUint32(0, true);
  const info = JSON.parse(new TextDecoder().decode(new Uint8Array(raw, 4, size))), base = 4 + size;
  const q = new Int16Array(raw, base + info.pos, info.n * 3), pos = Float32Array.from(q, (v) => v / info.q);
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.BufferAttribute(pos, 3)); g.setAttribute("rest", new T.BufferAttribute(pos.slice(), 3));
  g.setIndex(new T.BufferAttribute(new Uint16Array(raw, base + info.idx[0], info.idx[1]), 1)); g.computeVertexNormals();
  const normal = g.attributes.normal.array.slice(), names = Object.keys(info.morphs);
  g.morphAttributes.position = []; g.morphAttributes.normal = []; g.morphTargetsRelative = true;
  for (const name of names) {
    const [n, at] = info.morphs[name], ids = new Uint16Array(raw, base + at, n), moves = new Int16Array(raw, base + at + n * 2 + ((-n * 2) & 3), n * 3);
    const delta = new Float32Array(pos.length), moved = pos.slice();
    ids.forEach((id, i) => { for (let k = 0; k < 3; k++) { delta[id * 3 + k] = moves[i * 3 + k] / info.q; moved[id * 3 + k] += delta[id * 3 + k]; } });
    const tmp = new T.BufferGeometry(); tmp.setAttribute("position", new T.BufferAttribute(moved, 3)); tmp.setIndex(g.index); tmp.computeVertexNormals();
    g.morphAttributes.position.push(new T.BufferAttribute(delta, 3));
    g.morphAttributes.normal.push(new T.BufferAttribute(tmp.attributes.normal.array.map((v, i) => v - normal[i]), 3));
  }
  Object.values(info.groups).forEach(([start, count], i) => g.addGroup(start, count, i));
  return { g, names, info };
}

function eyeTexture(onlyLight) { // the pole of the sphere looks forward, rows are rings around the pupil
  return texture(1024, 1024, (g, w, h) => {
    const deg = h / 180, ring = (from, to, c) => { g.fillStyle = c; g.fillRect(0, from * deg, w, (to - from) * deg); };
    ring(0, 180, onlyLight ? "#000" : "#dfe1ea");
    if (!onlyLight) {
      const edge = g.createLinearGradient(0, 30 * deg, 0, 72 * deg); edge.addColorStop(0, "rgba(255,255,255,0)"); edge.addColorStop(1, "rgba(120,120,160,.6)"); g.fillStyle = edge; g.fillRect(0, 30 * deg, w, h);
      ring(0, 31, "#0b1a2b"); ring(29, 31.5, "#04070c");
      for (let i = 0; i < 48; i++) { g.fillStyle = "rgba(120,190,230,.16)"; g.fillRect((i / 48) * w, 16 * deg, w / 150, 11 * deg); }
    }
    const c = onlyLight ? "#7fe4ff" : "#8fe9ff"; ring(15, 17.6, c);
    g.fillStyle = c; for (let i = 0; i < 4; i++) g.fillRect(((i + 0.12) / 4) * w, 23.5 * deg, w * 0.19, 1.6 * deg); // four arcs
  });
}

export async function createRobot(place, { force = false, tall = 76 } = {}) {
  const view = document.createElement("canvas");
  const renderer = new T.WebGLRenderer({ canvas: view, antialias: true, alpha: true, failIfMajorPerformanceCaveat: !force, powerPreference: "low-power" });
  renderer.debug.onShaderError = () => { draw.broken = true; }; // the page then shows the flat drawing
  const stop = () => { renderer.dispose(); renderer.forceContextLoss(); };
  const gl = renderer.getContext(), more = gl.getExtension("WEBGL_debug_renderer_info");
  if (!force && /swiftshader|llvmpipe|software|basic render/i.test(gl.getParameter(more ? more.UNMASKED_RENDERER_WEBGL : gl.RENDERER))) { stop(); throw new Error("no graphics card"); }
  const head3d = await loadHead(new URL("./robot.bin", import.meta.url));
  renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.92;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFShadowMap;
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(20, 1, 10, 900);
  const maker = new T.PMREMGenerator(renderer); scene.environment = maker.fromScene(buildReflections(), 0.03).texture;
  const key = new T.DirectionalLight(0xfff6f0, 1.7); key.position.set(-50, 60, 95); key.target.position.set(0, -14, 0);
  key.castShadow = true; key.shadow.mapSize.set(1024, 1024); key.shadow.radius = 5; key.shadow.bias = -0.0006; key.shadow.normalBias = 0.12;
  Object.assign(key.shadow.camera, { left: -34, right: 34, top: 34, bottom: -50, near: 20, far: 220 });
  const rim = new T.DirectionalLight(0x9cc4ff, 1.5); rim.position.set(70, 25, -60); const rim2 = new T.DirectionalLight(0x7d9bff, 2); rim2.position.set(-70, 20, -60);
  scene.add(key, key.target, rim, rim2, new T.HemisphereLight(0xfff0e6, 0x6a5058, 0.55));

  const light = new T.MeshBasicMaterial({ color: TONES.off, toneMapped: false }), white = shell(0xeeebf3), black = shell(0x14121a, { roughness: 0.42 }), metal = new T.MeshStandardMaterial({ color: 0x8d88a0, metalness: 1, roughness: 0.28 });
  const { g, names, info } = head3d, [faceMap, faceArea] = facePaint(info.marks);
  const skin = painted(shell(0xf1eef4, { side: T.DoubleSide, roughness: 0.42, clearcoat: 0.6, clearcoatRoughness: 0.2 }), faceMap, faceArea, "if (vRest.y < -7.9 + 0.3 * (5.0 - vRest.z)) discard;",
    // A white mask in front, graphite behind it, and a dark joint between them.
    `float mask = vRest.z - (2.7 - 0.05 * max(vRest.y - 3.0, 0.0) - 0.4 * max(-2.0 - vRest.y, 0.0));
diffuseColor.rgb = mix(vec3(0.035, 0.034, 0.05), diffuseColor.rgb, smoothstep(-0.05, 0.05, mask));
diffuseColor.rgb *= mix(0.12, 1.0, smoothstep(0.0, 0.16, abs(mask - 0.4)));
if (!gl_FrontFacing) diffuseColor.rgb = vec3(0.16, 0.045, 0.06); // the inner side of the lips`);
  const inside = new T.MeshStandardMaterial({ color: 0x5a2836, roughness: 0.6 });
  const face = new T.Mesh(g, [skin, inside, new T.MeshStandardMaterial({ color: 0x6d5566, roughness: 0.7 }), new T.MeshPhysicalMaterial({ color: 0xa8515f, roughness: 0.35, clearcoat: 0.6 }), painted(new T.MeshPhysicalMaterial({ color: 0xf6f3ee, roughness: 0.25, clearcoat: 1 }), faceMap, faceArea, "if (abs(vRest.x) > 1.75) discard;", // the back teeth would come through the lips
      "diffuseColor.rgb = vec3(0.93, 0.91, 0.88) * smoothstep(2.1, 0.9, abs(vRest.x));")]);
  face.castShadow = face.receiveShadow = true; face.frustumCulled = false;
  const head = new T.Group(), inner = new T.Group(), pivot = new T.Vector3(0, -9, -1); head.position.copy(pivot); inner.position.copy(pivot).negate(); head.add(inner); inner.add(face);
  const eyeMap = eyeTexture(false), eyeLight = eyeTexture(true), eyes = info.eyes.map(({ c, r }) => {
    const e = new T.Mesh(new T.SphereGeometry(r, 48, 48).rotateX(Math.PI / 2), new T.MeshPhysicalMaterial({ map: eyeMap, emissive: 0xffffff, emissiveMap: eyeLight, emissiveIntensity: 0.9, roughness: 0.2, clearcoat: 1, clearcoatRoughness: 0.02, envMapIntensity: 0.9 }));
    e.position.set(...c); e.receiveShadow = true; inner.add(e); return e;
  });
  const ray = new T.Raycaster(); face.updateMatrixWorld();
  for (const s of [-1, 1]) for (const [x, y, size, lit] of [[6.1, 6.7, 0.62, true], [6.75, 4.7, 0.34, false]]) { // lamps on the temples
    ray.set(new T.Vector3(s * x, y, 40), new T.Vector3(0, 0, -1)); const hit = ray.intersectObject(new T.Mesh(g, new T.MeshBasicMaterial({ side: T.DoubleSide })))[0]; if (!hit) continue;
    const lampGroup = new T.Group(); lampGroup.position.copy(hit.point); lampGroup.lookAt(hit.point.clone().add(hit.face.normal));
    lampGroup.add(new T.Mesh(new T.TorusGeometry(size, size * 0.28, 14, 40), metal), new T.Mesh(new T.CylinderGeometry(size, size, 0.2, 40).rotateX(Math.PI / 2), black));
    if (lit) { const dot = new T.Mesh(new T.SphereGeometry(size * 0.55, 24, 16), light); dot.scale.z = 0.5; dot.position.z = 0.08; lampGroup.add(dot); }
    inner.add(lampGroup);
  }
  const arc = (x, y, z, tube, depth, m) => { // a frame over the head, from ear to ear
    const line = new T.CatmullRomCurve3(Array.from({ length: 41 }, (_, i) => { const a = (i / 40) * Math.PI; return new T.Vector3(Math.cos(a) * x, 1.2 + Math.sin(a) * y, 0); }));
    const b = new T.Mesh(new T.TubeGeometry(line, 90, tube, 16), m); b.scale.z = depth; b.position.z = z; b.castShadow = true; inner.add(b);
  };
  arc(8.35, 12.75, -1.4, 0.62, 3, black); arc(8.6, 13.05, -1.1, 0.34, 1.6, metal); arc(8.5, 12.98, 0.35, 0.09, 1, light);
  const boom = new T.CatmullRomCurve3([[9.1, 0.2, -0.6], [9.3, -2.2, 2.2], [8.1, -4.6, 6.6], [5.9, -5.7, 9.6], [4.1, -5.8, 10.9]].map((p) => new T.Vector3(...p))); // a microphone, like in a support service
  const rod = new T.Mesh(new T.TubeGeometry(boom, 70, 0.2, 12), black), foam = new T.Mesh(new T.CapsuleGeometry(0.62, 0.9, 10, 24).rotateZ(Math.PI / 2 - 0.25), new T.MeshStandardMaterial({ color: 0x1b1922, roughness: 0.95 })), tip = new T.Mesh(new T.TorusGeometry(0.42, 0.1, 10, 28).rotateY(Math.PI / 2 - 0.5), light);
  foam.position.set(3.6, -5.8, 11.1); tip.position.set(4.9, -5.8, 10.5); rod.castShadow = foam.castShadow = true; inner.add(rod, foam, tip);
  for (const s of [-1, 1]) { // ear pads with a light ring
    const pad = new T.Group(), disc = (r1, r2, h, m, x) => { const d = new T.Mesh(new T.CylinderGeometry(r1, r2, h, 56).rotateZ(Math.PI / 2), m); d.position.x = x; d.castShadow = true; pad.add(d); };
    disc(3.5, 3.5, 2, black, 0); const soft = new T.Mesh(new T.TorusGeometry(2.7, 0.95, 18, 56).rotateY(Math.PI / 2), black); soft.position.x = -1.1; pad.add(soft); disc(3.05, 3.4, 0.7, white, 1.4); disc(1.7, 1.9, 0.5, black, 1.8);
    const ring = new T.Mesh(new T.TorusGeometry(2.35, 0.17, 12, 56).rotateY(Math.PI / 2), light); ring.position.x = 1.76; pad.add(ring);
    pad.position.set(s * 8.3, 1.4, -1.2); pad.scale.set(s * 0.72, 0.92, 0.92); inner.add(pad);
  }
  const body = new T.Group(), torso = lathe([[-15.5, 5.2, 4.8, -1.5], [-17.5, 8.5, 5.8, -1.4], [-19.6, 14, 6.6, -1.2], [-22.5, 16.6, 7.6, -0.8], [-27, 15.6, 8.8, 0], [-32, 14.4, 9.6, 0.4], [-38, 12.6, 8.8, 0.2], [-46, 10.4, 7.6, 0], [-54, 11.2, 8, 0], [-70, 15, 9.8, 0]], (p) => {
    if (p[2] > 0) for (const s of [-1, 1]) p[2] += 2.9 * Math.exp(-(((p[0] - s * 6.3) / 4.5) ** 2 + ((p[1] + 31) / (p[1] > -31 ? 5.8 : 4.4)) ** 2));
  });
  torso.setAttribute("rest", torso.attributes.position);
  const [bodyMap, bodyArea] = bodyPaint(), chest = new T.Mesh(torso, painted(shell(0xeeebf3, { side: T.DoubleSide }), bodyMap, bodyArea)); chest.castShadow = chest.receiveShadow = true; body.add(chest);
  const core = new T.Mesh(new T.CylinderGeometry(1.35, 1.35, 0.7, 48).rotateX(Math.PI / 2), black), glow = new T.Mesh(new T.TorusGeometry(1.05, 0.2, 12, 48), light); core.position.set(0, -26.3, 9.2); glow.position.set(0, -26.3, 9.6); body.add(core, glow);
  const V = (x, y, z) => new T.Vector3(x, y, z), round = (r, m, p, sy = 1) => { const b = new T.Mesh(new T.SphereGeometry(r, 48, 32), m); b.position.copy(p); b.scale.y = sy; b.castShadow = b.receiveShadow = true; body.add(b); };
  for (const s of [-1, 1]) {
    const a = V(s * 18.6, -23, -0.8), b = V(s * 22.2, -44, -1), c = V(s * 11, -63, 13);
    round(4.6, black, V(s * 16.4, -23, -0.8), 1.05); round(5, white, a, 1.08);
    const arm = limb(V(s * 19, -26, -0.8), b, [[0, 3.6], [0.12, 4.1], [0.45, 4], [0.8, 3.3], [0.93, 2.6]], white), low = limb(b, c, [[0.08, 2.6], [0.2, 3.4], [0.5, 3.2], [0.9, 2.2], [1, 2]], white);
    const cuff = limb(V(s * 19, -26, -0.8), b, [[0.5, 4.06], [0.53, 4.12], [0.57, 4.05]], black); round(2.9, black, b);
    const joint = new T.Mesh(new T.CylinderGeometry(1.7, 1.7, 6.2, 40).rotateZ(Math.PI / 2), metal); joint.position.copy(b); body.add(joint, arm, low, cuff);
    for (const m of [arm, low]) m.castShadow = m.receiveShadow = true;
  }
  const rings = [];
  const column = new T.Mesh(lathe([[-3, 4.4, 4.4, -1.6], [-10, 4, 4, -1.2], [-15, 4.3, 4.2, -1.4], [-20, 7, 5.4, -1.4]], null, 48, 40), black); column.receiveShadow = true; body.add(column);
  for (let i = 0; i < 8; i++) { const r = new T.Mesh(new T.TorusGeometry(4.35 + (i > 5 ? (i - 5) * 0.5 : 0), 0.34, 14, 64).rotateX(Math.PI / 2), i === 5 ? light : i % 2 ? metal : black); r.position.set(0, -9.2 - i * 1.05, -1.25); r.castShadow = true; body.add(r); rings.push(r); }
  for (const s of [-1, 1]) body.add(limb(V(s * 3.9, -7, 2.2), V(s * 3.1, -18.5, 3.6), [[0, 0.42], [0.5, 0.42], [0.52, 0.7], [1, 0.7]], metal));
  body.scale.set(0.86, 0.9, 0.92); scene.add(head, body);

  // The room does not move, so it is drawn once, sharp, in the resolution of the screen.
  let width = 0, height = 0; const room = buildRoom(), back = document.createElement("canvas");
  function resize() {
    const w = place.clientWidth, h = place.clientHeight; if (!w || !h || (w === width && h === height)) return;
    width = w; height = h; renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.5)); renderer.setSize(w, h, false);
    const low = h < 200, need = low ? 36 : Math.max(h < 420 ? tall * 0.82 : tall, 58 / (w / h)); // the figure to the waist, shoulders always inside
    if (low) camera.setViewOffset(w, h, -w * 0.2, 0, w, h); else camera.clearViewOffset(); // the face beside the caption
    camera.aspect = w / h; camera.position.set(0, 3, need / 2 / Math.tan((camera.fov * Math.PI) / 360)); camera.lookAt(0, 20 - need / 2, 0); camera.updateProjectionMatrix();
    const far = camera.clone(); far.clearViewOffset(); far.fov = Math.min(56, 42 * Math.max(1, 1 / (w / h) * 0.9)); far.position.set(0, 0, 90); far.lookAt(0, 2, -200); far.updateProjectionMatrix();
    renderer.render(room, far);
    back.width = view.width; back.height = view.height; const c = back.getContext("2d"); c.drawImage(view, 0, 0);
    const shade = c.createRadialGradient(back.width / 2, back.height * 0.45, back.height * 0.2, back.width / 2, back.height * 0.5, back.width * 0.75);
    shade.addColorStop(0, "rgba(4,8,18,.06)"); shade.addColorStop(1, "rgba(4,8,18,.38)"); c.fillStyle = shade; c.fillRect(0, 0, back.width, back.height); // she stays the brightest
  }
  resize(); place.replaceChildren(back, view); const watcher = new ResizeObserver(resize); watcher.observe(place);

  const at = Object.fromEntries(names.map((n, i) => [n, i])), power = face.morphTargetInfluences, tone = new T.Color(TONES.off), calm = matchMedia("(prefers-reduced-motion: reduce)");
  let last = 0, drawn = 0, open = 0, wide = 0.5, gx = 0, gy = 0, tx = 0, ty = 0, tz = 0, brow = 0, smile = 0.3, blinkAt = 1500;
  function draw(now, mode, sound) {
    if (now - drawn < 30 || document.hidden) return; // about 30 frames a second are enough
    const dt = Math.min(0.1, (now - last) / 1000); last = drawn = now;
    const fast = 1 - Math.exp(-dt * 24), slow = 1 - Math.exp(-dt * 4), s = now / 1000, still = calm.matches, think = mode === "thinking", hear = mode === "hearing";
    open += (sound.open - open) * fast; if (open < 0.004) open = 0; wide += (sound.wide - wide) * fast * 0.6;
    power[at.jaw] = open * 0.42; power[at.funnel] = open * (1 - wide) * 0.75; power[at.pucker] = open * Math.max(0, 0.6 - wide) * 0.6; power[at.stretch] = open * wide * 0.25;
    smile += ((mode === "speaking" ? 0.35 : think ? 0.15 : 0.6) - smile) * slow; power[at.smile] = smile;
    brow += ((hear ? 0.75 : think ? 0.5 : open * 0.5) - brow) * slow; power[at.brow] = brow;
    if (now > blinkAt + 190) blinkAt = now + 2200 + Math.random() * 3200;
    const blink = still || now < blinkAt ? 0 : Math.sin(((now - blinkAt) / 190) * Math.PI); power[at.blink] = Math.max(0.1, blink);
    const wander = still ? 0 : 1; gx += ((think ? 0.3 : wander * Math.sin(s * 0.7) * 0.05) - gx) * slow; gy += ((think ? -0.2 : 0) - gy) * slow;
    for (const e of eyes) e.rotation.set(gy, gx, 0);
    tx += ((think ? -0.06 : hear ? 0.05 : wander * Math.sin(s * 0.9) * 0.02 + open * 0.05) - tx) * slow; ty += ((think ? 0.16 : wander * Math.sin(s * 0.45) * 0.09) - ty) * slow; tz += ((hear ? 0.07 : think ? -0.04 : wander * Math.sin(s * 0.6) * 0.02) - tz) * slow;
    head.rotation.set(tx, ty, tz); rings.forEach((r, i) => { const k = Math.max(0, 1 - i / 6) * 0.6; r.rotation.set(tx * k, 0, tz * k); });
    const breath = still ? 0 : Math.sin(s * 1.5); body.position.y = 2.3 + breath * 0.12; head.position.y = pivot.y + breath * 0.16;
    tone.lerp(new T.Color(TONES[mode] ?? TONES.off), slow); light.color.copy(tone).multiplyScalar(0.75 + (mode === "speaking" ? open * 0.6 : 0.2 + 0.15 * Math.sin(s * 3)));
    renderer.render(scene, camera);
  }
  draw.stop = () => { watcher.disconnect(); stop(); };
  return draw;
}
