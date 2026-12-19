import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { RotateCcw } from 'lucide-react';
import { CameraPreset, VehicleViewer3D } from '../components/viewer/VehicleViewer3D';
import { apiClient } from '../services/api';
import type { Vehicle } from '../types';

export function Vehicle3DStudioPage() {
  const [searchParams] = useSearchParams();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [selectedId, setSelectedId] = useState(searchParams.get('vehicleId') || '');
  const [selectedGeoId, setSelectedGeoId] = useState('');
  const [preset, setPreset] = useState<CameraPreset>('iso');
  const [resetNonce, setResetNonce] = useState(0);
  const [wireframe, setWireframe] = useState(false);
  const [showBoundingBox, setShowBoundingBox] = useState(true);
  const [showGrid, setShowGrid] = useState(true);
  const [modelFile, setModelFile] = useState<File | null>(null);

  useEffect(() => {
    apiClient
      .get<{ items: Vehicle[] }>('/vehicles')
      .then((res) => {
        setVehicles(res.data.items);
        if (!selectedId && res.data.items.length > 0) {
          setSelectedId(res.data.items[0].id);
        }
      })
      .catch(() => {});
  }, []);

  const vehicle = vehicles.find((v) => v.id === selectedId) || null;
  const activeGeo =
    vehicle?.geometries.find((g) => g.id === selectedGeoId) ||
    vehicle?.geometries[0] ||
    null;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
            Vehicle 3D Studio
          </h1>
          <p className="text-xs text-slate-400">
            Inspect CAD geometry or load a textured GLB vehicle model for a realistic 3D preview.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => {
              setSelectedId(e.target.value);
              setSelectedGeoId('');
            }}
            className="aero-input w-64"
          >
            <option value="">Select vehicle...</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.year} {v.manufacturer} {v.model}
              </option>
            ))}
          </select>

          <label className="aero-btn-secondary cursor-pointer text-xs">
            Load realistic car (.glb)
            <input
              type="file"
              accept=".glb,model/gltf-binary"
              className="hidden"
              onChange={(event) => setModelFile(event.target.files?.[0] ?? null)}
            />
          </label>
          {modelFile && (
            <button type="button" className="aero-btn-secondary text-xs" onClick={() => setModelFile(null)}>
              Clear model
            </button>
          )}
          {vehicle && vehicle.geometries.length > 0 && (
            <select
              value={activeGeo?.id || ''}
              onChange={(e) => setSelectedGeoId(e.target.value)}
              className="aero-input w-56"
            >
              {vehicle.geometries.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.file_name} ({g.file_format})
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      <div className="aero-panel flex flex-wrap items-center justify-between gap-3 p-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {(['iso', 'front', 'side', 'top', 'rear'] as CameraPreset[]).map((view) => (
            <button
              key={view}
              type="button"
              onClick={() => {
                setPreset(view);
                setResetNonce((n) => n + 1);
              }}
              className={`rounded-md px-3 py-1.5 text-xs font-medium capitalize transition ${
                preset === view
                  ? 'bg-cyan-500/20 text-cyan-400'
                  : 'bg-navy-800 text-slate-300 hover:bg-navy-700'
              }`}
            >
              {view === 'iso' ? 'Reset / Iso' : `${view} View`}
            </button>
          ))}
          <button
            type="button"
            onClick={() => setResetNonce((n) => n + 1)}
            className="aero-btn-secondary py-1.5 px-2.5 text-xs"
          >
            <RotateCcw size={13} /> Reset
          </button>
        </div>

        <div className="flex items-center gap-4 text-xs text-slate-300">
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={wireframe}
              onChange={(e) => setWireframe(e.target.checked)}
            />
            Wireframe
          </label>
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={showBoundingBox}
              onChange={(e) => setShowBoundingBox(e.target.checked)}
            />
            Bounding Box
          </label>
          <label className="flex items-center gap-1.5">
            <input
              type="checkbox"
              checked={showGrid}
              onChange={(e) => setShowGrid(e.target.checked)}
            />
            Ground Grid
          </label>
        </div>
      </div>

      <VehicleViewer3D
        vehicleId={vehicle?.id}
        modelFile={modelFile}
        specs={vehicle?.specs}
        geometry={activeGeo}
        preset={preset}
        resetNonce={resetNonce}
        wireframe={wireframe}
        showBoundingBox={showBoundingBox}
        showGrid={showGrid}
      />

      {modelFile && (
        <div className="aero-panel p-3 text-xs text-cyan-300">
          Previewing {modelFile.name}. This is a visual model preview; CFD-ready geometry should be validated separately before simulation.
        </div>
      )}

      {activeGeo && !modelFile && (
        <div className="aero-panel grid gap-4 p-4 text-xs sm:grid-cols-4">
          <div>
            <span className="text-slate-400">Status:</span>{' '}
            <span className="font-mono text-cyan-400">{activeGeo.validation_status}</span>
          </div>
          <div>
            <span className="text-slate-400">Triangles:</span>{' '}
            <span className="font-mono">{activeGeo.triangle_count ?? 'N/A'}</span>
          </div>
          <div>
            <span className="text-slate-400">Size:</span>{' '}
            <span className="font-mono">
              {(activeGeo.file_size_bytes / 1024).toFixed(1)} KB
            </span>
          </div>
          <div>
            <span className="text-slate-400">SHA-256:</span>{' '}
            <span className="font-mono">{activeGeo.sha256_hash.slice(0, 14)}…</span>
          </div>
        </div>
      )}
    </div>
  );
}
