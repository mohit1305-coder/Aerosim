import { OrbitControls, Grid, Box as DreiBox } from '@react-three/drei';
import { Canvas, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import { STLLoader } from 'three/examples/jsm/loaders/STLLoader.js';
import { OBJLoader } from 'three/examples/jsm/loaders/OBJLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import { apiClient } from '../../services/api';
import type { VehicleGeometry, VehicleSpecs } from '../../types';

export type CameraPreset = 'iso' | 'front' | 'side' | 'top' | 'rear';

function CameraController({
  preset,
  resetNonce,
}: {
  preset: CameraPreset;
  resetNonce: number;
}) {
  const { camera } = useThree();
  const controlsRef = useRef<OrbitControlsImpl | null>(null);

  useEffect(() => {
    const positions: Record<CameraPreset, [number, number, number]> = {
      iso: [5.5, 2.8, 5.5],
      front: [6.5, 1.1, 0.0],
      side: [0.0, 1.2, 6.5],
      top: [0.0, 7.5, 0.01],
      rear: [-6.5, 1.1, 0.0],
    };
    const [x, y, z] = positions[preset];
    camera.position.set(x, y, z);
    camera.lookAt(0, 0.7, 0);
    if (controlsRef.current) {
      controlsRef.current.target.set(0, 0.7, 0);
      controlsRef.current.update();
    }
  }, [preset, resetNonce, camera]);

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.08}
      minDistance={1.5}
      maxDistance={30}
    />
  );
}

function LoadedGeometryMesh({
  vehicleId,
  geometry,
  modelFile,
  wireframe,
  onLoadedBounds,
}: {
  vehicleId: string;
  geometry: VehicleGeometry;
  modelFile?: File | null;
  wireframe: boolean;
  onLoadedBounds: (size: [number, number, number]) => void;
}) {
  const [object3d, setObject3d] = useState<THREE.Object3D | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      const buf = modelFile
        ? await modelFile.arrayBuffer()
        : (await apiClient.get<ArrayBuffer>(
            `/vehicles/${vehicleId}/geometries/${geometry.id}/download?preview=true`,
            { responseType: 'arraybuffer' },
          )).data;
      if (cancelled) return;
      const fmt = modelFile ? 'GLB' : geometry.file_format.toUpperCase();
      let group = new THREE.Group();

      if (fmt === 'STL' || fmt === 'STEP') {
        const loader = new STLLoader();
        const geo = loader.parse(buf);
        geo.computeVertexNormals();
        const mat = new THREE.MeshStandardMaterial({
          color: '#38bdf8',
          metalness: 0.45,
          roughness: 0.35,
          wireframe,
        });
        group.add(new THREE.Mesh(geo, mat));
      } else if (fmt === 'OBJ') {
        const text = new TextDecoder().decode(buf);
        const obj = new OBJLoader().parse(text);
        obj.traverse((child) => {
          if ((child as THREE.Mesh).isMesh) {
            (child as THREE.Mesh).material = new THREE.MeshStandardMaterial({
              color: '#38bdf8',
              metalness: 0.45,
              roughness: 0.35,
              wireframe,
            });
          }
        });
        group = obj;
      } else if (fmt === 'GLB' || fmt === 'GLTF') {
        const gltf = await new Promise<{ scene: THREE.Group }>((resolve, reject) => {
          new GLTFLoader().parse(buf, '', resolve, reject);
        });
        group = gltf.scene;
        // Improve the appearance of imported automotive assets without replacing their textures.
        group.traverse((child) => {
          const mesh = child as THREE.Mesh;
          if (!mesh.isMesh) return;
          mesh.castShadow = true;
          mesh.receiveShadow = true;
          const materials = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
          const polished = materials.map((source) => {
            const material = source.clone() as THREE.Material & { metalness?: number; roughness?: number; wireframe?: boolean };
            if ('metalness' in material && material.metalness === 0) material.metalness = 0.18;
            if (
typeof material.roughness === 'number' &&
  material.roughness > 0.9
) {
  material.roughness = 0.72;
}
            if ('wireframe' in material) material.wireframe = wireframe;
            return material;
          });
          mesh.material = Array.isArray(mesh.material) ? polished : polished[0];
        });
      }

      const box = new THREE.Box3().setFromObject(group);
      const center = new THREE.Vector3();
      const size = new THREE.Vector3();
      box.getCenter(center);
      box.getSize(size);
      if (modelFile) {
        const maxDimension = Math.max(size.x, size.y, size.z) || 1;
        const scale = 4.8 / maxDimension;
        group.scale.setScalar(scale);
        group.position.set(-center.x * scale, -box.min.y * scale, -center.z * scale);
        onLoadedBounds([size.x * scale, size.y * scale, size.z * scale]);
      } else {
        group.position.set(-center.x, -box.min.y, -center.z);
        onLoadedBounds([size.x, size.y, size.z]);
      }
      setObject3d(group);
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [vehicleId, geometry.id, geometry.file_format, modelFile, wireframe, onLoadedBounds]);

  useEffect(() => {
    if (!object3d) return;
    object3d.traverse((child) => {
      if ((child as THREE.Mesh).isMesh) {
        const mat = (child as THREE.Mesh).material as THREE.MeshStandardMaterial;
        if (mat && 'wireframe' in mat) {
          mat.wireframe = wireframe;
        }
      }
    });
  }, [object3d, wireframe]);

  return object3d ? <primitive object={object3d} /> : null;
}

function ParametricEnvelope({
  specs,
  wireframe,
}: {
  specs?: VehicleSpecs | null;
  wireframe: boolean;
}) {
  const L = specs?.length_m ?? 4.5;
  const W = specs?.width_m ?? 1.85;
  const H = specs?.height_m ?? 1.42;
  const clearance = specs?.ground_clearance_m ?? 0.14;
  const wheelR = (specs?.wheel_diameter_m ?? 0.66) / 2;
  const tireW = specs?.tire_width_m ?? 0.235;

  const wheelPositions = useMemo<[number, number, number][]>(
    () => [
      [L * 0.31, wheelR, W * 0.46],
      [L * 0.31, wheelR, -W * 0.46],
      [-L * 0.31, wheelR, W * 0.46],
      [-L * 0.31, wheelR, -W * 0.46],
    ],
    [L, W, wheelR],
  );

  return (
    <group>
      {/* Lower chassis */}
      <mesh position={[0, clearance + (H - clearance) * 0.28, 0]} castShadow>
        <boxGeometry args={[L, (H - clearance) * 0.52, W]} />
        <meshStandardMaterial
          color="#0ea5e9"
          metalness={0.5}
          roughness={0.35}
          wireframe={wireframe}
        />
      </mesh>
      {/* Cabin greenhouse */}
      <mesh position={[-L * 0.05, clearance + (H - clearance) * 0.72, 0]} castShadow>
        <boxGeometry args={[L * 0.52, (H - clearance) * 0.38, W * 0.84]} />
        <meshStandardMaterial
          color="#38bdf8"
          metalness={0.3}
          roughness={0.25}
          wireframe={wireframe}
        />
      </mesh>
      {/* Wheels */}
      {wheelPositions.map((pos, idx) => (
        <mesh key={idx} position={pos} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[wheelR, wheelR, tireW, 24]} />
          <meshStandardMaterial color="#1e293b" roughness={0.8} wireframe={wireframe} />
        </mesh>
      ))}
    </group>
  );
}

export function VehicleViewer3D({
  vehicleId,
  specs,
  geometry,
  modelFile,
  preset,
  resetNonce,
  wireframe,
  showBoundingBox,
  showGrid,
}: {
  vehicleId?: string;
  specs?: VehicleSpecs | null;
  geometry?: VehicleGeometry | null;
  modelFile?: File | null;
  preset: CameraPreset;
  resetNonce: number;
  wireframe: boolean;
  showBoundingBox: boolean;
  showGrid: boolean;
}) {
  const [loadedSize, setLoadedSize] = useState<[number, number, number] | null>(null);
  const boxSize: [number, number, number] = loadedSize || [
    specs?.length_m ?? 4.5,
    specs?.height_m ?? 1.42,
    specs?.width_m ?? 1.85,
  ];

  return (
    <div className="relative h-[480px] w-full overflow-hidden rounded-xl border border-slate-800 bg-navy-950">
      <Canvas camera={{ position: [5.5, 2.8, 5.5], fov: 45 }} shadows>
        <color attach="background" args={['#070b14']} />
        <ambientLight intensity={0.85} />
        <hemisphereLight args={['#dbeafe', '#172033', 1.15]} />
        <directionalLight position={[8, 12, 6]} intensity={2.0} castShadow />
        <directionalLight position={[-6, 4, -6]} intensity={1.0} />
        <directionalLight position={[0, 5, 8]} intensity={0.75} />

        {showGrid && (
          <Grid
            args={[24, 24]}
            cellSize={0.5}
            cellColor="#1e293b"
            sectionSize={2}
            sectionColor="#334155"
            fadeDistance={28}
          />
        )}

        {modelFile ? (
          <LoadedGeometryMesh
            vehicleId={vehicleId || ''}
            geometry={{ id: 'local-preview', file_format: 'GLB' } as VehicleGeometry}
            modelFile={modelFile}
            wireframe={wireframe}
            onLoadedBounds={setLoadedSize}
          />
        ) : vehicleId && geometry ? (
          <LoadedGeometryMesh
            vehicleId={vehicleId}
            geometry={geometry}
            wireframe={wireframe}
            onLoadedBounds={setLoadedSize}
          />
        ) : (
          <ParametricEnvelope specs={specs} wireframe={wireframe} />
        )}

        {showBoundingBox && (
          <DreiBox args={boxSize} position={[0, boxSize[1] / 2, 0]}>
            <meshBasicMaterial color="#22d3ee" wireframe />
          </DreiBox>
        )}

        <CameraController preset={preset} resetNonce={resetNonce} />
      </Canvas>

      <div className="pointer-events-none absolute bottom-3 left-3 rounded-md bg-navy-900/85 px-2.5 py-1 text-[11px] font-mono text-slate-300">
        {modelFile
          ? `Local 3D model: ${modelFile.name}`
          : geometry
            ? `CAD Asset: ${geometry.file_name} (${geometry.file_format})`
            : 'Parametric Dimension Envelope (Upload STL/OBJ/GLB for exact CAD mesh)'}
      </div>
    </div>
  );
}
