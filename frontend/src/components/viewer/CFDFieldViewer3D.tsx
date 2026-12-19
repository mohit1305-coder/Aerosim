import { Grid, OrbitControls } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { useMemo } from 'react';
import * as THREE from 'three';

export interface SurfacePoint {
  x: number;
  y: number;
  z: number;
  p: number;
}

export function CFDFieldViewer3D({
  surfacePoints,
  showPressure,
  showWakeBox,
  opacity,
  domainLength,
  domainWidth,
  domainHeight,
}: {
  surfacePoints: SurfacePoint[];
  showPressure: boolean;
  showWakeBox: boolean;
  opacity: number;
  domainLength: number;
  domainWidth: number;
  domainHeight: number;
}) {
  const pointGeometry = useMemo(() => {
    if (!surfacePoints.length) return null;
    const positions = new Float32Array(surfacePoints.length * 3);
    const colors = new Float32Array(surfacePoints.length * 3);
    let minP = Infinity;
    let maxP = -Infinity;
    for (const pt of surfacePoints) {
      if (pt.p < minP) minP = pt.p;
      if (pt.p > maxP) maxP = pt.p;
    }
    const span = Math.max(1e-6, maxP - minP);
    const c = new THREE.Color();
    surfacePoints.forEach((pt, idx) => {
      positions[idx * 3] = pt.x;
      positions[idx * 3 + 1] = pt.z;
      positions[idx * 3 + 2] = pt.y;
      const t = (pt.p - minP) / span;
      // Blue (low pressure) -> Cyan -> Red (stagnation high pressure)
      c.setHSL((1 - t) * 0.66, 0.9, 0.55);
      colors[idx * 3] = c.r;
      colors[idx * 3 + 1] = c.g;
      colors[idx * 3 + 2] = c.b;
    });
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return geo;
  }, [surfacePoints]);

  return (
    <div className="relative h-[380px] w-full overflow-hidden rounded-xl border border-slate-800 bg-navy-950">
      <Canvas camera={{ position: [12, 7, 12], fov: 45 }}>
        <color attach="background" args={['#070b14']} />
        <ambientLight intensity={0.7} />
        <directionalLight position={[10, 15, 8]} intensity={1.1} />
        <Grid args={[50, 50]} cellColor="#1e293b" sectionColor="#334155" />

        {/* Virtual Wind Tunnel Domain Wireframe */}
        <mesh position={[domainLength * 0.2, domainHeight / 2, 0]}>
          <boxGeometry args={[domainLength, domainHeight, domainWidth]} />
          <meshBasicMaterial color="#0284c7" wireframe transparent opacity={0.35} />
        </mesh>

        {showWakeBox && (
          <mesh position={[4.0, 1.1, 0]}>
            <boxGeometry args={[8.5, 2.2, 2.8]} />
            <meshBasicMaterial color="#f59e0b" wireframe transparent opacity={0.45} />
          </mesh>
        )}

        {showPressure && pointGeometry && (
          <points geometry={pointGeometry}>
            <pointsMaterial size={0.08} vertexColors transparent opacity={opacity} />
          </points>
        )}

        <OrbitControls makeDefault />
      </Canvas>

      <div className="pointer-events-none absolute bottom-3 left-3 flex items-center gap-3 rounded-md bg-navy-900/90 px-3 py-1.5 text-[11px] font-mono text-slate-300">
        <span>Cp / Pressure Field:</span>
        <span className="h-2 w-24 rounded bg-gradient-to-r from-blue-500 via-cyan-400 to-red-500" />
        <span>
          {surfacePoints.length > 0
            ? `${surfacePoints.length} VTK samples`
            : 'Domain & Wake Preview (awaiting OpenFOAM VTK field output)'}
        </span>
      </div>
    </div>
  );
}
