/* Diwan Delta: a scroll-driven 3D model of the door panel.
   Built to the manufacturer's drawing (mm): 259.4 x 178.4 x 26, screen 217.4 x 136.4.
   One model per page; chapters in the HTML say which view to show and which parts to label. */
import * as THREE from './vendor/three.module.min.js';
import { RoundedBoxGeometry } from './vendor/RoundedBoxGeometry.js';
import { RoomEnvironment } from './vendor/RoomEnvironment.js';

const root = document.querySelector('.d3');
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ---------- reveal on scroll for the rest of the page */
const ro = 'IntersectionObserver' in window ? new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); ro.unobserve(e.target); } }), { threshold: 0.15 }) : null;
document.documentElement.classList.add('js');
document.querySelectorAll('.rv').forEach((el) => (ro ? ro.observe(el) : el.classList.add('in')));
document.querySelectorAll('video[data-auto]').forEach((v) => {
  if (!('IntersectionObserver' in window)) return;
  new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting && !reduce) { const p = v.play(); if (p && p.catch) p.catch(() => {}); } else v.pause(); }), { threshold: 0.3 }).observe(v);
});

if (root) start(root);

function start(root) {
  const canvas = root.querySelector('canvas');
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true }); }
  catch (e) { root.classList.add('no-webgl'); return; }
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(renderer), 0.04).texture;
  const cam = new THREE.PerspectiveCamera(28, 1, 0.1, 100);
  const key = new THREE.DirectionalLight(0xffffff, 1.1); key.position.set(3, 4, 6); scene.add(key);
  scene.add(new THREE.HemisphereLight(0xffffff, 0xdfe6e3, 0.6));

  /* ---------- the device, in millimetres, scaled to scene units */
  const S = 0.01, W = 259.4, H = 178.4;
  const dev = new THREE.Group(); dev.scale.setScalar(S); scene.add(dev);
  const mBody = new THREE.MeshPhysicalMaterial({ color: 0x151817, roughness: 0.48, metalness: 0.15, clearcoat: 0.25, clearcoatRoughness: 0.5 });
  const mRear = new THREE.MeshPhysicalMaterial({ color: 0x1b1f1e, roughness: 0.72, metalness: 0.05 });
  const mGlass = new THREE.MeshPhysicalMaterial({ color: 0x060707, roughness: 0.06, metalness: 0.0, clearcoat: 1, clearcoatRoughness: 0.04 });
  const mDark = new THREE.MeshStandardMaterial({ color: 0x0b0c0c, roughness: 0.6 });
  const mMetal = new THREE.MeshStandardMaterial({ color: 0x9aa3a1, roughness: 0.35, metalness: 0.85 });

  const body = new THREE.Mesh(new RoundedBoxGeometry(W, H, 18, 6, 9), mBody); dev.add(body);
  const rear = new THREE.Mesh(new RoundedBoxGeometry(238, 156, 10, 5, 7), mRear); rear.position.set(0, 3, -12); dev.add(rear);
  const glass = new THREE.Mesh(new RoundedBoxGeometry(W - 6, H - 6, 1, 4, 6), mGlass); glass.position.z = 8.9; dev.add(glass);

  // screen with the real Diwan door panel
  const screenMat = new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false });
  const tex = new THREE.TextureLoader().load(root.dataset.screen, (t) => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = renderer.capabilities.getMaxAnisotropy(); screenMat.map = t; screenMat.needsUpdate = true; draw(); });
  // the closing chapter shows the same room in use, in maroon
  const busyTex = root.dataset.busy ? new THREE.TextureLoader().load(root.dataset.busy, (t) => { t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = renderer.capabilities.getMaxAnisotropy(); }) : null;
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(217.4, 136.4), screenMat); screen.position.z = 9.45; dev.add(screen);

  // camera hole and sensor dot
  const camHole = new THREE.Mesh(new THREE.CircleGeometry(2.2, 32), new THREE.MeshPhysicalMaterial({ color: 0x0f1a24, roughness: 0.1, clearcoat: 1 })); camHole.position.set(0, H / 2 - 10.5, 9.46); dev.add(camHole);
  const dot = new THREE.Mesh(new THREE.CircleGeometry(2.3, 32), new THREE.MeshStandardMaterial({ color: 0x3a403e, roughness: 0.4 })); dot.position.set(0, -H / 2 + 10.5, 9.46); dev.add(dot);

  // light ring: a thin band round the whole edge, plus a soft halo
  const ringShape = roundedRect(W + 1.2, H + 1.2, 9.6); ringShape.holes.push(roundedRect(W - 1.2, H - 1.2, 8.4));
  const ringMat = new THREE.MeshBasicMaterial({ color: 0x0a786b, toneMapped: false });
  const ring = new THREE.Mesh(new THREE.ExtrudeGeometry(ringShape, { depth: 2.4, bevelEnabled: false, curveSegments: 24 }), ringMat); ring.position.z = 5.2; dev.add(ring);
  const haloShape = roundedRect(W + 7, H + 7, 13); haloShape.holes.push(roundedRect(W + 1.2, H + 1.2, 9.6));
  const haloMat = new THREE.MeshBasicMaterial({ color: 0x0a786b, transparent: true, opacity: 0.18, toneMapped: false, depthWrite: false });
  const halo = new THREE.Mesh(new THREE.ShapeGeometry(haloShape, 24), haloMat); halo.position.z = 6.4; dev.add(halo);

  // back: VESA plate, holes, speaker grilles, power button
  const vesa = new THREE.Mesh(new RoundedBoxGeometry(104, 104, 2.4, 2, 3), new THREE.MeshStandardMaterial({ color: 0x202423, roughness: 0.55, metalness: 0.2 })); vesa.position.set(0, 18, -18.2); dev.add(vesa);
  [[-37.5, 37.5], [37.5, 37.5], [-37.5, -37.5], [37.5, -37.5]].forEach(([x, y]) => { const h = new THREE.Mesh(new THREE.CircleGeometry(2.6, 24), mDark); h.position.set(x, 18 + y, -19.45); h.rotation.y = Math.PI; dev.add(h); });
  const grille = new THREE.MeshStandardMaterial({ map: dotTexture(), transparent: true, roughness: 0.8 });
  [-1, 1].forEach((s) => { const g = new THREE.Mesh(new THREE.PlaneGeometry(52, 40), grille); g.position.set(s * 88, 48, -17.05); g.rotation.y = Math.PI; dev.add(g); });
  const pwr = new THREE.Mesh(new THREE.CylinderGeometry(5, 5, 1.2, 32), mMetal); pwr.rotation.x = Math.PI / 2; pwr.position.set(-92, -58, -17.4); dev.add(pwr);

  // bottom edge ports, from the drawing (left to right, seen from the front)
  const y0 = -H / 2 - 0.2;
  const port = (x, w, d, color = 0x050606, z = -2) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, 1.2, d), new THREE.MeshStandardMaterial({ color, roughness: 0.5 })); m.position.set(x, y0, z); dev.add(m); return m; };
  const round = (x, r, color = 0x050606, z = -2) => { const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 1.2, 28), new THREE.MeshStandardMaterial({ color, roughness: 0.5 })); m.position.set(x, y0, z); dev.add(m); return m; };
  round(-82.4, 3.2);                       // DC in
  port(-67.6, 8, 3);                       // micro USB OTG
  port(-49.8, 16, 12.5); port(-49.8, 12, 9, 0x1a1a1a, -2.2); // RJ45
  round(-36.9, 0.9);                       // recovery
  port(-4.4, 13.5, 5.6); port(-4.4, 12, 2.2, 0xd9dcdb, -2.4); // USB with serial
  port(13.8, 13.5, 5.6); port(13.8, 12, 2.2, 0x1f6fd1, -2.4); // USB 3.0 (blue)
  round(31.4, 3);                          // earphone
  port(54.5, 25, 2.4);                     // SD card
  port(87, 15, 1.8);                       // SIM (optional)

  // NFC / RFID pulses on the lower bezel
  const pulseMat = (c) => new THREE.MeshBasicMaterial({ color: c, transparent: true, opacity: 0, toneMapped: false, depthWrite: false, side: THREE.DoubleSide });
  const pulses = [];
  [[-82, -H / 2 + 10.5], [-3, -H / 2 + 10.5]].forEach(([x, y]) => { for (let i = 0; i < 3; i++) { const p = new THREE.Mesh(new THREE.RingGeometry(5, 6.2, 48), pulseMat(0x187373)); p.position.set(x, y, 9.6); p.userData.phase = i / 3; dev.add(p); pulses.push(p); } });

  /* ---------- anchors for the callouts (mm, device space) */
  const A = {
    screen: [-70, 30, 9.5], ring: [W / 2 + 0.6, 40, 6.4], ringtop: [40, H / 2 + 0.6, 6.4], depth: [W / 2, -40, -3], width: [0, H / 2, 9],
    vesa: [37.5, 55.5, -19.5], speaker: [-88, 48, -17], power: [-92, -58, -18],
    dc: [-82.4, y0, -2], otg: [-67.6, y0, -2], rj45: [-49.8, y0, -2], recovery: [-36.9, y0, -2], serial: [-4.4, y0, -2], usb3: [13.8, y0, -2], audio: [31.4, y0, -2], sd: [54.5, y0, -2], sim: [87, y0, -2],
    nfc: [-82, -H / 2 + 10.5, 9.6], rfid: [-3, -H / 2 + 10.5, 9.6], camera: [0, H / 2 - 10.5, 9.5], mic: [0, H / 2, 0], sensor: [0, -H / 2 + 10.5, 9.5],
  };

  /* ---------- views (rotation in radians, distance, frame offset in scene units) */
  const C = { free: 0x0a786b, soon: 0xd0b26c, checkin: 0x187373, busy: 0x8a1b22 };
  const V = {
    front:   { rx: 0.04, ry: -0.18, d: 6.4, x: 0.0,  y: 0.0,  ring: 'free' },
    ring:    { rx: 0.16, ry: -0.7,  d: 6.2, x: 0.0,  y: 0.0,  ring: 'cycle' },
    profile: { rx: 0.08, ry: -1.32, d: 6.6, x: 0.1,  y: 0.0,  s: 0.85, ring: 'free' },
    back:    { rx: 0.12, ry: 2.8,   d: 7.0, x: 0.0,  y: 0.0,  s: 0.9, ring: 'free' },
    ports:   { rx: -1.25, ry: 0.0,  d: 6.4, x: 0.0,  y: 0.44, s: 0.75, ring: 'free' },
    power:   { rx: -1.0, ry: 0.35,  d: 3.8, x: 0.5,  y: 0.25, s: 0.9, ring: 'free' },
    nfc:     { rx: -0.06, ry: 0.08, d: 3.6, x: 0.42, y: 0.72, ring: 'checkin' },
    camera:  { rx: 0.1,  ry: -0.1,  d: 4.6, x: 0.3,  y: -0.62, ring: 'free' },
    final:   { rx: 0.02, ry: 0.0,   d: 6.2, x: 0.0,  y: 0.0,  ring: 'busy', screen: 1 },
  };
  const steps = [...root.querySelectorAll('.d3-step')];
  const views = steps.map((s) => V[s.dataset.view] || V.front);
  const calls = steps.map((s) => [...s.querySelectorAll('[data-a]')]);
  const layer = root.querySelector('.d3-calls'), svg = root.querySelector('.d3-lines');
  const labels = calls.map((list) => list.map((li) => { const el = document.createElement('div'); el.className = 'd3-call'; el.innerHTML = li.innerHTML; layer.append(el); const ln = document.createElementNS('http://www.w3.org/2000/svg', 'line'); const dt = document.createElementNS('http://www.w3.org/2000/svg', 'circle'); dt.setAttribute('r', 4); svg.append(ln, dt); return { el, ln, dt, a: li.dataset.a, dx: +li.dataset.dx || 0, dy: +li.dataset.dy || -60 }; }));
  const rtl = document.documentElement.dir === 'rtl';
  const bar = root.querySelector('.d3-bar i');

  /* ---------- scroll progress to pose */
  const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const lerp = (a, b, t) => a + (b - a) * t;
  let cur = 0, wide = true, inView = false, color = new THREE.Color(C.free);
  function progress() {
    const r = root.getBoundingClientRect(); const total = r.height - innerHeight;
    return Math.max(0, Math.min(1, -r.top / Math.max(1, total))) * (steps.length - 1);
  }
  function pose(c) {
    const i = Math.floor(c), f = c - i, a = views[i], b = views[Math.min(i + 1, views.length - 1)];
    const t = ease(Math.max(0, Math.min(1, (f - 0.3) / 0.4)));
    const sa = a.s ?? 1.05, sb = b.s ?? 1.05;
    return { rx: lerp(a.rx, b.rx, t), ry: lerp(a.ry, b.ry, t), d: lerp(a.d, b.d, t), x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t), s: lerp(sa, sb, t), active: f < 0.5 ? i : Math.min(i + 1, views.length - 1), t };
  }
  function size() {
    const w = canvas.clientWidth, h = canvas.clientHeight; wide = w > 900;
    renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix();
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  }
  addEventListener('resize', () => { size(); draw(); });
  const v3 = new THREE.Vector3();
  function project(a) { v3.set(a[0], a[1], a[2]); dev.localToWorld(v3); v3.project(cam); return [(v3.x * 0.5 + 0.5) * canvas.clientWidth, (-v3.y * 0.5 + 0.5) * canvas.clientHeight, v3.z]; }

  function draw(time = performance.now()) {
    cur = progress(); const p = pose(cur);
    const sx = wide ? (rtl ? -p.s : p.s) : 0;             // product sits beside the text on wide screens
    dev.rotation.set(p.rx, p.ry, 0);
    const dist = p.d * (wide ? 1 : 1.6 * Math.max(1, 0.62 / cam.aspect));
    // on phones the text card sits below, so the panel rides in the upper part of the screen
    dev.position.set(p.x + sx * (p.d / 6.2), p.y * (wide ? 1 : 0.8) + (wide ? 0 : 0.36 * dist * Math.tan(Math.PI * 14 / 180)), 0);
    cam.position.set(0, 0, dist); cam.lookAt(0, 0, 0);
    if (bar) bar.style.width = (cur / Math.max(1, steps.length - 1)) * 100 + '%';
    // ring colour
    const v = views[p.active]; let target;
    if (v.ring === 'cycle' && !reduce) { const k = Math.floor(time / 1400) % 4; target = new THREE.Color([C.free, C.soon, C.checkin, C.busy][k]); }
    else target = new THREE.Color(C[v.ring] || C.free);
    color.lerp(target, 0.08); ringMat.color.copy(color); haloMat.color.copy(color);
    haloMat.opacity += ((v.ring === 'busy' ? 0.07 : 0.16) - haloMat.opacity) * 0.08;
    const want = v.screen && busyTex && busyTex.image ? busyTex : tex;
    if (screenMat.map && screenMat.map !== want && want.image) { screenMat.map = want; screenMat.needsUpdate = true; }
    // NFC / RFID pulses
    const showPulse = v === V.nfc ? 1 : 0;
    pulses.forEach((m) => { const ph = ((time / 1600) + m.userData.phase) % 1; m.scale.setScalar(1 + ph * 3.2); m.material.opacity = showPulse * (1 - ph) * 0.55; });
    renderer.render(scene, cam);
    // step text and callouts
    steps.forEach((s, i) => s.classList.toggle('on', i === p.active));
    labels.forEach((list, i) => list.forEach((L) => {
      const on = i === p.active && p.t < 0.05 || i === p.active && p.t > 0.95 || (i === p.active && (cur - Math.floor(cur) < 0.3 || cur - Math.floor(cur) > 0.7));
      const [x, y, z] = project(A[L.a] || [0, 0, 0]);
      const ox = rtl ? -L.dx : L.dx, lx = x + ox, ly = y + L.dy;
      L.el.style.transform = `translate(${lx}px, ${ly}px) translate(${ox < 0 ? '-100%' : '0'}, -50%)`;
      L.el.classList.toggle('on', on && z < 1);
      L.ln.setAttribute('x1', x); L.ln.setAttribute('y1', y); L.ln.setAttribute('x2', lx); L.ln.setAttribute('y2', ly);
      L.dt.setAttribute('cx', x); L.dt.setAttribute('cy', y);
      L.ln.style.opacity = L.dt.style.opacity = on ? 1 : 0;
    }));
  }
  function loop(t) { if (inView) { draw(t); requestAnimationFrame(loop); } }
  new IntersectionObserver((es) => { inView = es[0].isIntersecting; if (inView) requestAnimationFrame(loop); }, { rootMargin: '200px' }).observe(root);
  size(); draw();
}

function roundedRect(w, h, r) {
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r);
  s.quadraticCurveTo(x + w, y + h, x + w - r, y + h); s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r);
  s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y); return s;
}
function dotTexture() {
  const c = document.createElement('canvas'); c.width = 260; c.height = 200; const g = c.getContext('2d');
  g.fillStyle = 'rgba(0,0,0,0)'; g.fillRect(0, 0, 260, 200); g.fillStyle = '#060707';
  for (let y = 8; y < 200; y += 12) for (let x = 8 + ((y / 12) % 2) * 6; x < 260; x += 12) { g.beginPath(); g.arc(x, y, 3, 0, Math.PI * 2); g.fill(); }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
