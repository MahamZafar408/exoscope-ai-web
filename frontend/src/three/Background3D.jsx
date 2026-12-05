import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { disposeScene, makeRenderer, makeStars, observeSize, prefersReducedMotion, webglAvailable } from './helpers';

/** Fixed, full-page drifting starfield (decorative). */
export default function Background3D() {
  const host = useRef(null);
  useEffect(() => {
    if (!webglAvailable() || !host.current) return undefined;
    const renderer = makeRenderer(host.current, { maxDpr: 1.5 });
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 400);
    camera.position.z = 0.1;
    const near = makeStars(1400, 30, 120, 0.9);
    const far = makeStars(900, 120, 220, 1.4);
    scene.add(near, far);
    const stop = observeSize(host.current, (w, h) => {
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    });
    const mouse = { x: 0, y: 0 };
    const onMove = (e) => {
      mouse.x = (e.clientX / window.innerWidth - 0.5) * 2;
      mouse.y = (e.clientY / window.innerHeight - 0.5) * 2;
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    const reduced = prefersReducedMotion();
    let raf = 0;
    let last = performance.now();
    const loop = (now) => {
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      near.rotation.y += dt * 0.012;
      far.rotation.y -= dt * 0.006;
      camera.rotation.y += (-mouse.x * 0.06 - camera.rotation.y) * 0.03;
      camera.rotation.x += (-mouse.y * 0.04 - camera.rotation.x) * 0.03;
      renderer.render(scene, camera);
      raf = requestAnimationFrame(loop);
    };
    if (reduced) renderer.render(scene, camera);
    else raf = requestAnimationFrame(loop);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('pointermove', onMove);
      stop();
      disposeScene(scene, renderer);
    };
  }, []);
  return <div className="bg-canvas" ref={host} aria-hidden="true" />;
}
