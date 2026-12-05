import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import {
  bandTexture, disposeScene, glowTexture, makeRenderer, makeStars, observeSize,
  prefersReducedMotion, webglAvailable,
} from './helpers';

/** Decorative hero: a glowing star with three orbiting planets. */
export default function HeroScene() {
  const host = useRef(null);
  useEffect(() => {
    if (!webglAvailable() || !host.current) return undefined;
    const renderer = makeRenderer(host.current);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 100);
    camera.position.set(0, 3.4, 12.5);
    camera.lookAt(0, 0, 0);

    const world = new THREE.Group();
    world.rotation.x = 0.18;
    scene.add(world);
    scene.add(makeStars(500, 18, 40, 0.22));

    // star
    const star = new THREE.Mesh(
      new THREE.SphereGeometry(1.15, 48, 48),
      new THREE.MeshBasicMaterial({ color: 0xdbeafe }),
    );
    const glow = new THREE.Sprite(new THREE.SpriteMaterial({
      map: glowTexture('#ffffff', 'rgba(96,165,250,0.65)'), transparent: true, depthWrite: false,
      blending: THREE.AdditiveBlending,
    }));
    glow.scale.set(8.5, 8.5, 1);
    world.add(star, glow);
    world.add(new THREE.PointLight(0xbcd8ff, 1400, 0, 2));
    scene.add(new THREE.AmbientLight(0x3050a0, 0.55));

    const defs = [
      { r: 3.1, size: 0.3, speed: 0.9, tilt: 0.08, tex: ['#6aa3ff', '#3b6fd8', '#9cc3ff', '#2748a8'], seed: 3 },
      { r: 4.7, size: 0.5, speed: 0.55, tilt: -0.12, tex: ['#22d3ee', '#0e7490', '#67e8f9', '#155e75'], seed: 11, ring: true },
      { r: 6.4, size: 0.36, speed: 0.33, tilt: 0.16, tex: ['#818cf8', '#4f46e5', '#a5b4fc', '#312e81'], seed: 7 },
    ];
    const planets = defs.map((d, i) => {
      const pivot = new THREE.Group();
      pivot.rotation.z = d.tilt;
      const mesh = new THREE.Mesh(
        new THREE.SphereGeometry(d.size, 40, 40),
        new THREE.MeshStandardMaterial({ map: bandTexture(d.tex, d.seed), roughness: 0.75, metalness: 0.05 }),
      );
      const atmo = new THREE.Mesh(
        new THREE.SphereGeometry(d.size * 1.14, 32, 32),
        new THREE.MeshBasicMaterial({ color: 0x60a5fa, transparent: true, opacity: 0.16, side: THREE.BackSide, blending: THREE.AdditiveBlending, depthWrite: false }),
      );
      mesh.add(atmo);
      if (d.ring) {
        const ring = new THREE.Mesh(
          new THREE.RingGeometry(d.size * 1.5, d.size * 2.25, 64),
          new THREE.MeshBasicMaterial({ color: 0x93c5fd, transparent: true, opacity: 0.35, side: THREE.DoubleSide, depthWrite: false }),
        );
        ring.rotation.x = Math.PI / 2.3;
        mesh.add(ring);
      }
      pivot.add(mesh);
      const pts = [];
      for (let k = 0; k <= 160; k++) pts.push(new THREE.Vector3(Math.cos((k / 160) * Math.PI * 2) * d.r, 0, Math.sin((k / 160) * Math.PI * 2) * d.r));
      pivot.add(new THREE.Line(
        new THREE.BufferGeometry().setFromPoints(pts),
        new THREE.LineBasicMaterial({ color: 0x3b82f6, transparent: true, opacity: 0.28 }),
      ));
      world.add(pivot);
      return { ...d, mesh, phase: i * 2.1 };
    });

    const stop = observeSize(host.current, (w, h) => {
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    });
    const mouse = { x: 0, y: 0 };
    const onMove = (e) => {
      const b = host.current.getBoundingClientRect();
      mouse.x = ((e.clientX - b.left) / b.width - 0.5) * 2;
      mouse.y = ((e.clientY - b.top) / b.height - 0.5) * 2;
    };
    window.addEventListener('pointermove', onMove, { passive: true });

    const place = (t) => {
      planets.forEach((p) => {
        const a = p.phase + t * p.speed * 0.5;
        p.mesh.position.set(Math.cos(a) * p.r, 0, Math.sin(a) * p.r);
        p.mesh.rotation.y = t * 0.6;
      });
    };
    let raf = 0;
    const clock = new THREE.Clock();
    const loop = () => {
      const t = clock.getElapsedTime();
      place(t);
      world.rotation.y += (mouse.x * 0.35 - world.rotation.y) * 0.04;
      world.rotation.x += (0.18 + mouse.y * 0.12 - world.rotation.x) * 0.04;
      glow.material.opacity = 0.92 + Math.sin(t * 1.6) * 0.08;
      renderer.render(scene, camera);
      raf = requestAnimationFrame(loop);
    };
    if (prefersReducedMotion()) { place(0); renderer.render(scene, camera); } else loop();
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('pointermove', onMove);
      stop();
      disposeScene(scene, renderer);
    };
  }, []);
  return <div className="hero__canvas" ref={host} role="img" aria-label="Animated 3D illustration of planets orbiting a star" />;
}
