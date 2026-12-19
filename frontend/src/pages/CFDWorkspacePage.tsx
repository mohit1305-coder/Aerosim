import { FormEvent, useEffect, useState } from 'react';
import { Download, Play, XCircle } from 'lucide-react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { CFDFieldViewer3D, SurfacePoint } from '../components/viewer/CFDFieldViewer3D';
import { apiClient } from '../services/api';
import { useUIStore } from '../store/uiStore';
import type { Vehicle } from '../types';

interface SimJob {
  id: string;
  status: string;
  progress_pct: number;
  current_stage: string;
  execution_backend: string;
  error_message?: string | null;
}

interface SimResult {
  drag_force_n?: number | null;
  lift_force_n?: number | null;
  cd?: number | null;
  cl?: number | null;
  mesh_cell_count?: number | null;
  is_converged: boolean;
  validation_status: string;
  residuals_json?: Record<string, number[]> | null;
  field_summary_json?: { surface_pressure_samples?: SurfacePoint[] } | null;
}

interface SimulationItem {
  id: string;
  name: string;
  status: string;
  vehicle_id: string;
  created_at: string;
  jobs: SimJob[];
  result?: SimResult | null;
}

export function CFDWorkspacePage() {
  const { pushToast } = useUIStore();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [sims, setSims] = useState<SimulationItem[]>([]);
  const [selectedSim, setSelectedSim] = useState<SimulationItem | null>(null);
  const [name, setName] = useState('External Aero RANS');
  const [vehicleId, setVehicleId] = useState('');
  const [solver, setSolver] = useState<'simpleFoam' | 'pimpleFoam'>('simpleFoam');
  const [turbulence, setTurbulence] = useState<'kOmegaSST' | 'kEpsilon'>('kOmegaSST');
  const [meshPreset, setMeshPreset] = useState<'coarse' | 'medium' | 'fine'>('medium');
  const [velocity, setVelocity] = useState(30.56);
  const [yawDeg, setYawDeg] = useState(0);
  const [domainLength, setDomainLength] = useState(40);
  const [domainWidth, setDomainWidth] = useState(16);
  const [domainHeight, setDomainHeight] = useState(10);
  const [movingGround, setMovingGround] = useState(true);
  const [rotatingWheels, setRotatingWheels] = useState(true);
  const [showPressure, setShowPressure] = useState(true);
  const [showWakeBox, setShowWakeBox] = useState(true);
  const [opacity, setOpacity] = useState(0.9);

  async function loadAll() {
    try {
      const [vRes, sRes] = await Promise.all([
        apiClient.get<{ items: Vehicle[] }>('/vehicles'),
        apiClient.get<SimulationItem[]>('/simulations'),
      ]);
      setVehicles(vRes.data.items);
      setSims(sRes.data);
      if (!vehicleId && vRes.data.items.length > 0) setVehicleId(vRes.data.items[0].id);
      if (!selectedSim && sRes.data.length > 0) setSelectedSim(sRes.data[0]);
    } catch {
      // Handled gracefully
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!vehicleId) return;
    try {
      const res = await apiClient.post<SimulationItem>('/simulations', {
        name,
        vehicle_id: vehicleId,
        solver_name: solver,
        turbulence_model: turbulence,
        mesh_preset: meshPreset,
        inlet_velocity_mps: Number(velocity),
        yaw_angle_deg: Number(yawDeg),
        domain_length_m: Number(domainLength),
        domain_width_m: Number(domainWidth),
        domain_height_m: Number(domainHeight),
        moving_ground: movingGround,
        rotating_wheels: rotatingWheels,
      });
      setSelectedSim(res.data);
      pushToast({
        type: 'info',
        title: `Simulation ${res.data.status}`,
        message: res.data.jobs[0]?.current_stage,
      });
      await loadAll();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Failed to submit CFD case.';
      pushToast({ type: 'error', title: 'CFD submission error', message: msg });
    }
  }

  async function handleDownloadCase(simId: string) {
    const res = await apiClient.get<Blob>(`/simulations/${simId}/case-bundle`, {
      responseType: 'blob',
    });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `aerosim_openfoam_case_${simId}.tar.gz`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleCancel(simId: string) {
    await apiClient.post(`/simulations/${simId}/cancel`);
    pushToast({ type: 'warning', title: 'Simulation cancelled' });
    await loadAll();
  }

  const residualRows = (() => {
    const r = selectedSim?.result?.residuals_json;
    if (!r) return [];
    const ux = r.Ux || [];
    const p = r.p || [];
    const len = Math.max(ux.length, p.length);
    return Array.from({ length: len }, (_, i) => ({
      iter: i + 1,
      Ux: ux[i],
      p: p[i],
    }));
  })();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          OpenFOAM CFD Workspace
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Generate OpenFOAM v2312 / snappyHexMesh cases, run Docker/native CFD workers, monitor convergence, and inspect VTK fields.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <form onSubmit={handleSubmit} className="aero-panel space-y-3 p-5 lg:col-span-4">
          <h2 className="text-base font-semibold">Case Configuration</h2>
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="aero-input"
            placeholder="Simulation name"
          />
          <select
            required
            value={vehicleId}
            onChange={(e) => setVehicleId(e.target.value)}
            className="aero-input"
          >
            <option value="">Select vehicle</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.year} {v.manufacturer} {v.model}
              </option>
            ))}
          </select>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-[11px] text-slate-400">Solver</label>
              <select
                value={solver}
                onChange={(e) => setSolver(e.target.value as 'simpleFoam' | 'pimpleFoam')}
                className="aero-input"
              >
                <option value="simpleFoam">simpleFoam (Steady)</option>
                <option value="pimpleFoam">pimpleFoam (Transient)</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Turbulence</label>
              <select
                value={turbulence}
                onChange={(e) => setTurbulence(e.target.value as 'kOmegaSST' | 'kEpsilon')}
                className="aero-input"
              >
                <option value="kOmegaSST">k-ω SST</option>
                <option value="kEpsilon">k-ε</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Mesh Preset</label>
              <select
                value={meshPreset}
                onChange={(e) => setMeshPreset(e.target.value as 'coarse' | 'medium' | 'fine')}
                className="aero-input"
              >
                <option value="coarse">Coarse</option>
                <option value="medium">Medium</option>
                <option value="fine">Fine</option>
              </select>
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Inlet Speed (m/s)</label>
              <input
                type="number"
                step="any"
                value={velocity}
                onChange={(e) => setVelocity(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Yaw Angle (°)</label>
              <input
                type="number"
                step="any"
                value={yawDeg}
                onChange={(e) => setYawDeg(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Tunnel L×W×H (m)</label>
              <div className="flex gap-1">
                <input
                  type="number"
                  value={domainLength}
                  onChange={(e) => setDomainLength(Number(e.target.value))}
                  className="aero-input px-1.5"
                />
                <input
                  type="number"
                  value={domainWidth}
                  onChange={(e) => setDomainWidth(Number(e.target.value))}
                  className="aero-input px-1.5"
                />
                <input
                  type="number"
                  value={domainHeight}
                  onChange={(e) => setDomainHeight(Number(e.target.value))}
                  className="aero-input px-1.5"
                />
              </div>
            </div>
          </div>

          <div className="flex gap-4 text-xs text-slate-300">
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={movingGround}
                onChange={(e) => setMovingGround(e.target.checked)}
              />
              Moving Ground
            </label>
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={rotatingWheels}
                onChange={(e) => setRotatingWheels(e.target.checked)}
              />
              Rotating Wheels
            </label>
          </div>

          <button type="submit" disabled={!vehicleId} className="aero-btn-primary w-full">
            <Play size={15} /> Build & Launch OpenFOAM Job
          </button>
        </form>

        <div className="space-y-4 lg:col-span-8">
          <div className="aero-panel flex flex-wrap items-center justify-between gap-2 p-3 text-xs">
            <div className="flex gap-4">
              <label className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={showPressure}
                  onChange={(e) => setShowPressure(e.target.checked)}
                />
                Surface Pressure Field
              </label>
              <label className="flex items-center gap-1.5">
                <input
                  type="checkbox"
                  checked={showWakeBox}
                  onChange={(e) => setShowWakeBox(e.target.checked)}
                />
                Wake Refinement Region
              </label>
            </div>
            <div className="flex items-center gap-2">
              <span>Opacity</span>
              <input
                type="range"
                min={0.2}
                max={1}
                step={0.1}
                value={opacity}
                onChange={(e) => setOpacity(Number(e.target.value))}
              />
            </div>
          </div>

          <CFDFieldViewer3D
            surfacePoints={selectedSim?.result?.field_summary_json?.surface_pressure_samples || []}
            showPressure={showPressure}
            showWakeBox={showWakeBox}
            opacity={opacity}
            domainLength={domainLength}
            domainWidth={domainWidth}
            domainHeight={domainHeight}
          />

          <div className="aero-panel p-5">
            <h2 className="mb-3 text-sm font-semibold">Simulation Queue & Case Bundles</h2>
            {sims.length === 0 ? (
              <div className="text-xs text-slate-400">No CFD simulations submitted yet.</div>
            ) : (
              <div className="space-y-2">
                {sims.map((sim) => (
                  <div
                    key={sim.id}
                    onClick={() => setSelectedSim(sim)}
                    className={`cursor-pointer rounded-lg border p-3 text-xs transition ${
                      selectedSim?.id === sim.id
                        ? 'border-cyan-500 bg-cyan-500/10'
                        : 'border-slate-800 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold">{sim.name}</span>
                        <span className="ml-2 rounded bg-navy-800 px-2 py-0.5 font-mono text-cyan-400">
                          {sim.status}
                        </span>
                      </div>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleDownloadCase(sim.id);
                          }}
                          className="aero-btn-secondary py-1 px-2 text-[11px]"
                        >
                          <Download size={12} /> OpenFOAM .tar.gz
                        </button>
                        {['QUEUED', 'MESHING', 'SOLVING'].includes(sim.status) && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              void handleCancel(sim.id);
                            }}
                            className="aero-btn-secondary py-1 px-2 text-[11px] text-red-400"
                          >
                            <XCircle size={12} /> Cancel
                          </button>
                        )}
                      </div>
                    </div>
                    {sim.jobs[0]?.error_message && (
                      <div className="mt-1.5 text-[11px] text-amber-300">
                        {sim.jobs[0].error_message}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {residualRows.length > 0 && (
            <div className="aero-panel p-5">
              <h3 className="mb-2 text-sm font-semibold">Solver Residual Convergence</h3>
              <div className="h-48 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={residualRows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="iter" stroke="#94a3b8" />
                    <YAxis stroke="#94a3b8" scale="log" domain={['auto', 'auto']} />
                    <Tooltip contentStyle={{ backgroundColor: '#0b1120', borderColor: '#1e293b' }} />
                    <Line type="monotone" dataKey="Ux" stroke="#22d3ee" dot={false} />
                    <Line type="monotone" dataKey="p" stroke="#f59e0b" dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
