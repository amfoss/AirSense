import React, { useEffect, useRef } from 'react';
import * as THREE from 'three';

export default function HumanFigure3D({ state }) {
  const ref = useRef(null);
  const stateRef = useRef(state);
  stateRef.current = state;

  useEffect(() => {
    const box = ref.current;
    const w = box.clientWidth || 600;
    const h = 240;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#111827');
    const camera = new THREE.PerspectiveCamera(45, w / h, 0.1, 50);
    camera.position.set(0, 1.5, 3.5);
    camera.lookAt(0, 1, 0);

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(w, h);
    box.replaceChildren(renderer.domElement);
    scene.add(new THREE.GridHelper(6, 12, '#374151', '#1f2937'));

    const mat = new THREE.MeshBasicMaterial({ color: '#9ca3af' });
    const person = new THREE.Group();
    person.rotation.y = 0.6;
    scene.add(person);

    const add = (geo, x, y) => {
      const m = new THREE.Mesh(geo, mat);
      m.position.set(x, y, 0);
      person.add(m);
      return m;
    };

    const arm = new THREE.BoxGeometry(0.08, 0.55, 0.08).translate(0, -0.27, 0);
    const leg = new THREE.BoxGeometry(0.1, 0.65, 0.1).translate(0, -0.32, 0);
    add(new THREE.SphereGeometry(0.18), 0, 1.65);
    add(new THREE.BoxGeometry(0.18, 0.65, 0.12), 0, 1.1);
    const lArm = add(arm, -0.18, 1.38);
    const rArm = add(arm, 0.18, 1.38);
    const lLeg = add(leg, -0.09, 0.78);
    const rLeg = add(leg, 0.09, 0.78);

    let t = 0;
    let id = 0;
    const loop = () => {
      id = requestAnimationFrame(loop);
      const s = stateRef.current;
      const a = s === 'MOTION' ? Math.sin((t += 0.12)) * 0.7 : 0;
      mat.color.set(s === 'MOTION' ? '#ef4444' : s === 'STILL' ? '#22c55e' : '#9ca3af');
      lArm.rotation.x = rLeg.rotation.x = a;
      rArm.rotation.x = lLeg.rotation.x = -a;
      renderer.render(scene, camera);
    };
    loop();

    return () => {
      cancelAnimationFrame(id);
      renderer.dispose();
    };
  }, []);

  return <div ref={ref} style={{ width: '100%', height: 240 }} />;
}
