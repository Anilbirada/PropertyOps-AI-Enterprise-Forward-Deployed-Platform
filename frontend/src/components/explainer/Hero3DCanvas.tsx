"use client";

import React, { useEffect, useRef, useState } from "react";
import * as THREE from "three";

interface Hero3DCanvasProps {
  mode?:
    | "hero"
    | "problem"
    | "platform"
    | "agents"
    | "rag"
    | "workflow"
    | "approval"
    | "integrations"
    | "monitoring"
    | "reveal";
  className?: string;
  posterSrc?: string;
}

export function Hero3DCanvas({
  mode = "hero",
  className = "",
  posterSrc = "/media/propertyops-3d-poster.jpg",
}: Hero3DCanvasProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const modeRef = useRef(mode);
  const [webglFailed, setWebglFailed] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    modeRef.current = mode;
  }, [mode]);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
      setReducedMotion(mq.matches);
    }
  }, []);

  useEffect(() => {
    if (reducedMotion || !containerRef.current) return;
    const container = containerRef.current;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
    } catch {
      setWebglFailed(true);
      return;
    }

    const width = container.clientWidth || 640;
    const height = container.clientHeight || 400;
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setClearColor(0x000000, 0);
    container.innerHTML = "";
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, width / height, 0.1, 100);
    camera.position.set(0, 3.6, 10.2);
    camera.lookAt(0, 0.2, 0);

    // Enterprise studio lighting (bright white / soft blue / crisp rim)
    const ambient = new THREE.AmbientLight(0xffffff, 1.35);
    scene.add(ambient);

    const keyLight = new THREE.DirectionalLight(0xeef4ff, 1.8);
    keyLight.position.set(6, 10, 7);
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight(0xc7d2fe, 0.9);
    fillLight.position.set(-6, 4, -5);
    scene.add(fillLight);

    const rimLight = new THREE.PointLight(0x06b6d4, 1.4, 24);
    rimLight.position.set(0, 3.5, 4);
    scene.add(rimLight);

    const root = new THREE.Group();
    scene.add(root);

    // Subtle reflective enterprise floor grid
    const grid = new THREE.GridHelper(16, 16, 0xcbd5e1, 0xe2e8f0);
    grid.position.y = -1.6;
    (grid.material as THREE.Material).transparent = true;
    (grid.material as THREE.Material).opacity = 0.45;
    root.add(grid);

    // Central crystalline AI Orchestration Hub
    const hubMat = new THREE.MeshPhysicalMaterial({
      color: 0x2563eb,
      emissive: 0x1d4ed8,
      emissiveIntensity: 0.25,
      metalness: 0.15,
      roughness: 0.12,
      transmission: 0.45,
      transparent: true,
      opacity: 0.92,
      clearcoat: 1.0,
    });
    const hub = new THREE.Mesh(new THREE.OctahedronGeometry(0.95, 1), hubMat);
    hub.position.set(0, 0.65, 0);
    root.add(hub);

    // Inner glowing core
    const core = new THREE.Mesh(
      new THREE.IcosahedronGeometry(0.42, 0),
      new THREE.MeshBasicMaterial({ color: 0x38bdf8, wireframe: true })
    );
    hub.add(core);

    // Warm Amber Human Approval Governance Ring
    const approvalRing = new THREE.Mesh(
      new THREE.TorusGeometry(1.75, 0.06, 20, 96),
      new THREE.MeshStandardMaterial({
        color: 0xf59e0b,
        emissive: 0xd97706,
        emissiveIntensity: 0.3,
        metalness: 0.6,
        roughness: 0.25,
      })
    );
    approvalRing.rotation.x = Math.PI / 2.25;
    approvalRing.position.set(0, 0.65, 0);
    root.add(approvalRing);

    // Outer Indigo Data Ring
    const dataRing = new THREE.Mesh(
      new THREE.TorusGeometry(2.6, 0.025, 16, 120),
      new THREE.MeshStandardMaterial({ color: 0x4f46e5, metalness: 0.4, roughness: 0.3, transparent: true, opacity: 0.65 })
    );
    dataRing.rotation.x = Math.PI / 2;
    dataRing.position.set(0, 0.1, 0);
    root.add(dataRing);

    // 4 Translucent Glass Property Towers (Isometric REIT Portfolio)
    const towers: THREE.Mesh[] = [];
    const towerSpecs = [
      { x: -3.2, z: -1.4, w: 0.9, h: 2.6, c: 0xdbeafe },
      { x: -2.2, z: 1.5, w: 0.8, h: 1.9, c: 0xe0e7ff },
      { x: 3.1, z: -1.1, w: 0.95, h: 2.9, c: 0xcffafe },
      { x: 2.3, z: 1.6, w: 0.78, h: 2.0, c: 0xdbeafe },
    ];
    towerSpecs.forEach((t) => {
      const mat = new THREE.MeshPhysicalMaterial({
        color: t.c,
        metalness: 0.08,
        roughness: 0.15,
        transparent: true,
        opacity: 0.82,
        clearcoat: 0.8,
      });
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(t.w, t.h, t.w), mat);
      mesh.position.set(t.x, -1.6 + t.h / 2, t.z);
      const edges = new THREE.LineSegments(
        new THREE.EdgesGeometry(new THREE.BoxGeometry(t.w, t.h, t.w)),
        new THREE.LineBasicMaterial({ color: 0x3b82f6, transparent: true, opacity: 0.45 })
      );
      mesh.add(edges);
      root.add(mesh);
      towers.push(mesh);
    });

    // 5 Orbiting LangGraph Specialist AI Agent Satellites
    const agentColors = [0x2563eb, 0x06b6d4, 0x4f46e5, 0x0284c7, 0xf59e0b];
    const agents: THREE.Mesh[] = [];
    const connectors: THREE.Line[] = [];

    agentColors.forEach((col, idx) => {
      const sat = new THREE.Mesh(
        new THREE.SphereGeometry(0.28, 24, 24),
        new THREE.MeshStandardMaterial({
          color: col,
          emissive: col,
          emissiveIntensity: 0.25,
          metalness: 0.3,
          roughness: 0.2,
        })
      );
      const ang = (idx / agentColors.length) * Math.PI * 2;
      sat.position.set(Math.cos(ang) * 2.6, 0.7, Math.sin(ang) * 2.6);
      root.add(sat);
      agents.push(sat);

      const lineGeo = new THREE.BufferGeometry().setFromPoints([
        new THREE.Vector3(0, 0.65, 0),
        sat.position.clone(),
      ]);
      const line = new THREE.Line(
        lineGeo,
        new THREE.LineBasicMaterial({ color: col, transparent: true, opacity: 0.55 })
      );
      root.add(line);
      connectors.push(line);
    });

    // Subtle floating data particles (document chunks / telemetry signals)
    const pCount = 48;
    const pPos = new Float32Array(pCount * 3);
    for (let i = 0; i < pCount; i++) {
      const r = 1.6 + Math.random() * 3.8;
      const a = Math.random() * Math.PI * 2;
      pPos[i * 3] = Math.cos(a) * r;
      pPos[i * 3 + 1] = -0.8 + Math.random() * 3.4;
      pPos[i * 3 + 2] = Math.sin(a) * r;
    }
    const pGeo = new THREE.BufferGeometry();
    pGeo.setAttribute("position", new THREE.BufferAttribute(pPos, 3));
    const particles = new THREE.Points(
      pGeo,
      new THREE.PointsMaterial({ color: 0x3b82f6, size: 0.08, transparent: true, opacity: 0.55 })
    );
    root.add(particles);

    // Resize observer
    const ro = new ResizeObserver(() => {
      if (!container) return;
      const w = container.clientWidth || 640;
      const h = container.clientHeight || 400;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    });
    ro.observe(container);

    let rafId = 0;
    const clock = new THREE.Clock();

    const animate = () => {
      rafId = requestAnimationFrame(animate);
      const t = clock.getElapsedTime();
      const activeMode = modeRef.current;

      // Scene-specific camera & 3D choreography across all 9 explainer scenes
      const targetCamZ = activeMode === "agents" ? 8.4 : activeMode === "approval" ? 7.8 : activeMode === "problem" ? 11.2 : 10.0;
      camera.position.z += (targetCamZ - camera.position.z) * 0.04;
      camera.lookAt(0, 0.35, 0);

      const spinSpeed = activeMode === "problem" ? 0.08 : activeMode === "agents" ? 0.32 : 0.16;
      root.rotation.y = Math.sin(t * 0.18) * 0.25 + t * spinSpeed * 0.35;

      hub.rotation.y = t * 0.55;
      hub.rotation.x = Math.sin(t * 0.7) * 0.2;
      hub.position.y = 0.65 + Math.sin(t * 1.4) * 0.12;
      core.rotation.y = -t * 1.2;

      // Highlight warm amber approval ring during governance scene
      const ringScale = activeMode === "approval" ? 1.18 + Math.sin(t * 3) * 0.04 : 1.0;
      approvalRing.scale.setScalar(ringScale);
      approvalRing.rotation.z = t * (activeMode === "approval" ? 0.9 : 0.25);

      dataRing.rotation.z = -t * 0.15;

      // Animate 5 orbiting AI agents & dynamic optical lines
      agents.forEach((sat, idx) => {
        const orbitR = activeMode === "problem" ? 3.9 : activeMode === "agents" ? 2.15 : 2.6;
        const ang = (idx / agents.length) * Math.PI * 2 + t * (activeMode === "problem" ? 0.15 : 0.52);
        const yOff = activeMode === "rag" ? Math.sin(t * 2 + idx) * 0.9 : Math.sin(t * 1.3 + idx * 1.1) * 0.35;
        sat.position.set(Math.cos(ang) * orbitR, 0.65 + yOff, Math.sin(ang) * orbitR);

        const attr = connectors[idx].geometry.getAttribute("position") as THREE.BufferAttribute;
        attr.setXYZ(0, 0, hub.position.y, 0);
        attr.setXYZ(1, sat.position.x, sat.position.y, sat.position.z);
        attr.needsUpdate = true;
      });

      // Gentle vertical breathing on glass property towers
      towers.forEach((tw, idx) => {
        const baseH = towerSpecs[idx].h;
        const spread = activeMode === "problem" ? 1.22 : activeMode === "integrations" ? 1.12 : 1.0;
        tw.position.x += (towerSpecs[idx].x * spread - tw.position.x) * 0.04;
        tw.position.y = -1.6 + baseH / 2 + Math.sin(t * 1.1 + idx) * (activeMode === "problem" ? 0.14 : 0.05);
      });

      particles.rotation.y = t * 0.08;
      renderer.render(scene, camera);
    };

    animate();

    return () => {
      cancelAnimationFrame(rafId);
      ro.disconnect();
      renderer.dispose();
    };
  }, [reducedMotion]);

  if (webglFailed || reducedMotion) {
    return (
      <div className={`relative overflow-hidden rounded-2xl bg-gradient-to-br from-blue-50 via-white to-indigo-50 ${className}`}>
        <img
          src={posterSrc}
          alt="PropertyOps AI 3D Platform Architecture"
          className="h-full w-full object-cover"
        />
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      aria-label="Interactive 3D visualization of PropertyOps AI enterprise platform"
      className={`relative h-full w-full ${className}`}
    />
  );
}
