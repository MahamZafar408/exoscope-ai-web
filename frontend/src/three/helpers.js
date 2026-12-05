import * as THREE from 'three';

export function webglAvailable() {
  try {
    const c = document.createElement('canvas');
    return !!(window.WebGLRenderingContext && (c.getContext('webgl2') || c.getContext('webgl')));
  } catch {
    return false;
  }
}

export const prefersReducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

/** Soft round sprite texture (white centre fading to transparent). */
export function glowTexture(inner = '#ffffff', mid = 'rgba(147,197,253,0.55)') {
  const size = 128;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  g.addColorStop(0, inner);
  g.addColorStop(0.25, mid);
  g.addColorStop(1, 'rgba(0,0,0,0)');
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** Banded gas-giant style texture. */
export function bandTexture(palette, seed = 1) {
  const w = 256, h = 128;
  const canvas = document.createElement('canvas');
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext('2d');
  let s = seed;
  const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  let y = 0;
  while (y < h) {
    const bh = 4 + rnd() * 14;
    ctx.fillStyle = palette[Math.floor(rnd() * palette.length)];
    ctx.fillRect(0, y, w, bh + 1);
    y += bh;
  }
  ctx.globalAlpha = 0.12;
  for (let i = 0; i < 400; i++) {
    ctx.fillStyle = rnd() > 0.5 ? '#ffffff' : '#001030';
    ctx.fillRect(rnd() * w, rnd() * h, 10 + rnd() * 40, 1 + rnd() * 2);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export function makeStars(count, radiusMin, radiusMax, size) {
  const pos = new Float32Array(count * 3);
  const col = new Float32Array(count * 3);
  const palette = [new THREE.Color('#ffffff'), new THREE.Color('#9ec5ff'), new THREE.Color('#67e8f9'), new THREE.Color('#c4b5fd')];
  for (let i = 0; i < count; i++) {
    const r = radiusMin + Math.random() * (radiusMax - radiusMin);
    const th = Math.random() * Math.PI * 2;
    const ph = Math.acos(2 * Math.random() - 1);
    pos[i * 3] = r * Math.sin(ph) * Math.cos(th);
    pos[i * 3 + 1] = r * Math.sin(ph) * Math.sin(th);
    pos[i * 3 + 2] = r * Math.cos(ph);
    const c = palette[Math.floor(Math.random() * palette.length)];
    const k = 0.45 + Math.random() * 0.55;
    col[i * 3] = c.r * k; col[i * 3 + 1] = c.g * k; col[i * 3 + 2] = c.b * k;
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const mat = new THREE.PointsMaterial({
    size, map: glowTexture('#ffffff', 'rgba(255,255,255,0.6)'), vertexColors: true,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true,
  });
  return new THREE.Points(geo, mat);
}

export function makeRenderer(canvasOrParent, { alpha = true, maxDpr = 2 } = {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, maxDpr));
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  canvasOrParent.appendChild(renderer.domElement);
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  renderer.domElement.style.display = 'block';
  return renderer;
}

export function observeSize(el, onSize) {
  const ro = new ResizeObserver(() => onSize(el.clientWidth || 1, el.clientHeight || 1));
  ro.observe(el);
  onSize(el.clientWidth || 1, el.clientHeight || 1);
  return () => ro.disconnect();
}

export function disposeScene(scene, renderer) {
  scene.traverse((o) => {
    if (o.geometry) o.geometry.dispose();
    const mats = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
    mats.forEach((m) => {
      if (m.map) m.map.dispose();
      m.dispose();
    });
  });
  renderer.dispose();
  renderer.domElement.remove();
}
