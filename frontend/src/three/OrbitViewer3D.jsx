import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { Pause, Play, RotateCcw } from 'lucide-react';
import {
  disposeScene, glowTexture, makeRenderer, makeStars, observeSize, prefersReducedMotion, webglAvailable,
} from './helpers';

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const smooth = (x) => x * x * (3 - 2 * x);
const ORBIT_SECONDS = 9; // one animated orbit at 1x

/** Geometry derived from the supplied ephemeris and measured depth (illustrative, not to scale). */
function useGeometry({ period, durationHours, depthPpm }) {
  return useMemo(() => {
    const depth = depthPpm ? depthPpm * 1e-6 : null;
    const k = clamp(depth ? Math.sqrt(depth) : 0.08, 0.05, 0.4);
    const halfAngle = Math.min(Math.PI * (durationHours / 24) / period, 0.9);
    const r = clamp((1 + k) / Math.sin(halfAngle), 3.2, 14);
    const elev = Math.asin(clamp(0.45 / r, 0.02, 0.6));
    const depthFrac = depth ?? k * k;
    return { k, halfAngle, r, elev, depthFrac, hasDepth: !!depth };
  }, [period, durationHours, depthPpm]);
}

function brightness(theta, g) {
  if (Math.cos(theta) <= 0) return 1;
  const x = g.r * Math.sin(theta);
  const y = g.r * Math.cos(theta) * Math.sin(g.elev);
  const d = Math.hypot(x, y);
  const f = clamp((1 + g.k - d) / (2 * g.k), 0, 1);
  return 1 - g.depthFrac * smooth(f);
}

function LightStrip({ g, dotRef }) {
  const W = 300, H = 46;
  const path = useMemo(() => {
    const n = 360;
    const maxDip = g.depthFrac * 1.2 || 1e-4;
    let d = '';
    for (let i = 0; i <= n; i++) {
      const theta = -Math.PI + (i / n) * Math.PI * 2;
      const y = 6 + ((1 - brightness(theta, g)) / maxDip) * (H - 14);
      d += `${i ? 'L' : 'M'}${((i / n) * W).toFixed(1)},${y.toFixed(2)}`;
    }
    return d;
  }, [g]);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" height="46" role="img" aria-label="Brightness of the star as the planet orbits">
      <line x1="0" x2={W} y1="6" y2="6" stroke="rgba(147,197,253,.25)" strokeDasharray="3 4" />
      <path d={path} fill="none" stroke="#60a5fa" strokeWidth="2" strokeLinejoin="round" />
      <circle ref={dotRef} cx={W / 2} cy="6" r="4.5" fill="#22d3ee" stroke="#fff" strokeWidth="1.2" />
    </svg>
  );
}

export default function OrbitViewer3D({ period, durationHours, depthPpm }) {
  const geo = useGeometry({ period, durationHours, depthPpm });
  const host = useRef(null);
  const dotRef = useRef(null);
  const hudRef = useRef(null);
  const [view, setView] = useState('orbit');
  const [speed, setSpeed] = useState(1);
  const [playing, setPlaying] = useState(true);
  const [supported] = useState(() => webglAvailable());
  const ctl = useRef({ view: 'orbit', speed: 1, playing: true, resetKey: 0 });
  ctl.current.view = view; ctl.current.speed = speed; ctl.current.playing = playing;

  useEffect(() => {
    if (!supported || !host.current) return undefined;
    const g = geo;
    const renderer = makeRenderer(host.current);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 400);
    const dist = g.r * 2.4 + 6;
    const tDist = g.r * 2 + 8; // camera well beyond the orbit so the planet never passes behind it
    const VIEWS = {
      orbit: { pos: new THREE.Vector3(0, dist * Math.sin(0.5), dist * Math.cos(0.5)), fov: 38 },
      transit: {
        pos: new THREE.Vector3(0, tDist * Math.sin(g.elev), tDist * Math.cos(g.elev)),
        fov: THREE.MathUtils.radToDeg(2 * Math.atan(2.7 / tDist)), // telephoto: star fills the frame
      },
      top: { pos: new THREE.Vector3(0, dist * 1.05, 0.001), fov: 38 },
    };
    camera.position.copy(VIEWS.orbit.pos);
    camera.fov = VIEWS.orbit.fov;
    camera.updateProjectionMatrix();
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.enablePan = false;
    controls.minDistance = 4;
    controls.maxDistance = dist * 2.2;
    controls.target.set(0, 0, 0);

    scene.add(makeStars(700, 60, 140, 0.8));
    const star = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 48), new THREE.MeshBasicMaterial({ color: 0xe0edff }));
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({
      map: glowTexture('#ffffff', 'rgba(96,165,250,0.6)'), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    }));
    glow.scale.set(7, 7, 1);
    scene.add(star, glow);
    scene.add(new THREE.PointLight(0xcfe3ff, g.r * g.r * 9, 0, 2));
    scene.add(new THREE.AmbientLight(0x4a6ac0, 0.7));

    const planet = new THREE.Mesh(
      new THREE.SphereGeometry(g.k, 40, 40),
      new THREE.MeshStandardMaterial({ color: 0x7fa8ff, roughness: 0.8 }),
    );
    scene.add(planet);
    // glowing marker so the (tiny) planet stays visible from far away; fades out in the close-up
    const marker = new THREE.Sprite(new THREE.SpriteMaterial({
      map: glowTexture('#ffffff', 'rgba(34,211,238,0.85)'), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    }));
    scene.add(marker);

    const ringPts = [];
    for (let i = 0; i <= 200; i++) {
      const a = (i / 200) * Math.PI * 2;
      ringPts.push(new THREE.Vector3(Math.sin(a) * g.r, 0, Math.cos(a) * g.r));
    }
    scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(ringPts), new THREE.LineBasicMaterial({ color: 0x3b82f6, transparent: true, opacity: 0.45 })));
    const arcPts = [];
    for (let i = 0; i <= 40; i++) {
      const a = -g.halfAngle + (i / 40) * g.halfAngle * 2;
      arcPts.push(new THREE.Vector3(Math.sin(a) * g.r, 0, Math.cos(a) * g.r));
    }
    scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(arcPts), new THREE.LineBasicMaterial({ color: 0x22d3ee })));

    const stop = observeSize(host.current, (w, h) => {
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    });

    let theta = -g.halfAngle * 3.2;
    let tween = null;
    let lastView = 'orbit';
    let lastReset = 0;
    const startTween = (v) => {
      tween = { from: camera.position.clone(), to: v.pos.clone(), f0: camera.fov, f1: v.fov, t0: performance.now(), dur: 800 };
      controls.enabled = false;
    };
    const update = (dt) => {
      const c = ctl.current;
      if (c.view !== lastView || c.resetKey !== lastReset) {
        lastView = c.view; lastReset = c.resetKey;
        startTween(VIEWS[c.view]);
      }
      if (tween) {
        const p = clamp((performance.now() - tween.t0) / tween.dur, 0, 1);
        camera.position.lerpVectors(tween.from, tween.to, smooth(p));
        camera.fov = tween.f0 + (tween.f1 - tween.f0) * smooth(p);
        camera.updateProjectionMatrix();
        if (p >= 1) { tween = null; controls.enabled = true; }
      }
      // slow motion around each transit so the brief dip can actually be watched
      const zone = smooth(1 - clamp(Math.abs(theta) / (4 * g.halfAngle), 0, 1));
      const slow = 1 - 0.92 * zone;
      if (c.playing) theta += (dt * c.speed * slow * Math.PI * 2) / ORBIT_SECONDS;
      theta = ((theta + Math.PI) % (Math.PI * 2)) - Math.PI;
      planet.position.set(Math.sin(theta) * g.r, 0, Math.cos(theta) * g.r);
      const b = brightness(theta, g);
      marker.position.copy(planet.position);
      marker.scale.setScalar(camera.position.distanceTo(planet.position) * 0.05);
      marker.material.opacity = clamp((camera.fov - 14) / 14, 0, 1);
      if (dotRef.current) {
        const maxDip = g.depthFrac * 1.2 || 1e-4;
        dotRef.current.setAttribute('cx', (((theta + Math.PI) / (Math.PI * 2)) * 300).toFixed(1));
        dotRef.current.setAttribute('cy', (6 + ((1 - b) / maxDip) * 32).toFixed(2));
      }
      if (hudRef.current) {
        const drop = (1 - b) * 100;
        hudRef.current.textContent = drop > 0.0005 ? `Transit: starlight −${drop.toFixed(drop < 0.1 ? 3 : 2)}%` : 'No transit: full brightness';
        hudRef.current.style.color = drop > 0.0005 ? '#22d3ee' : '#a3b6dc';
      }
      glow.material.opacity = 0.95;
      controls.update();
      renderer.render(scene, camera);
    };

    let raf = 0;
    let last = performance.now();
    const loop = (now) => {
      update(Math.min((now - last) / 1000, 0.05));
      last = now;
      raf = requestAnimationFrame(loop);
    };
    if (prefersReducedMotion()) {
      ctl.current.playing = false;
      update(0);
    } else raf = requestAnimationFrame(loop);
    const redrawStatic = () => { if (!raf) update(0); };
    controls.addEventListener('change', redrawStatic);
    return () => {
      cancelAnimationFrame(raf);
      controls.dispose();
      stop();
      disposeScene(scene, renderer);
    };
  }, [geo, supported]);

  if (!supported) {
    return (
      <div className="orbit__stage" style={{ display: 'grid', placeItems: 'center', padding: 24, textAlign: 'center' }}>
        <p>3D view needs WebGL, which is not available in this browser. Everything else works normally.</p>
      </div>
    );
  }
  return (
    <div className="orbit__stage">
      <div className="orbit__canvas" ref={host} />
      <div className="orbit__ctrl">
        <div className="seg" role="group" aria-label="Camera view">
          <button type="button" aria-pressed={view === 'orbit'} onClick={() => setView('orbit')}>Orbit view</button>
          <button type="button" aria-pressed={view === 'transit'} onClick={() => setView('transit')}>Transit close-up</button>
          <button type="button" aria-pressed={view === 'top'} onClick={() => setView('top')}>Top view</button>
        </div>
        <div className="seg" role="group" aria-label="Speed">
          {[0.5, 1, 2].map((s) => (
            <button key={s} type="button" aria-pressed={speed === s} onClick={() => setSpeed(s)}>{s}×</button>
          ))}
        </div>
        <div className="seg">
          <button type="button" onClick={() => setPlaying((p) => !p)} aria-label={playing ? 'Pause' : 'Play'}>
            {playing ? <Pause size={14} /> : <Play size={14} />}
          </button>
          <button type="button" onClick={() => { ctl.current.resetKey += 1; setView('orbit'); }} aria-label="Reset camera"><RotateCcw size={14} /></button>
        </div>
      </div>
      <div className="orbit__hud">
        <div className="orbit__hud-top">
          <span>Light seen from Earth</span>
          <span ref={hudRef}>No transit: full brightness</span>
        </div>
        <LightStrip g={geo} dotRef={dotRef} />
      </div>
    </div>
  );
}
