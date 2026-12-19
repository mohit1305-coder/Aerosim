import { FormEvent, useEffect, useState } from 'react';
import { Copy, FileText, Plus } from 'lucide-react';
import { apiClient } from '../services/api';
import { useUIStore } from '../store/uiStore';
import type { Vehicle } from '../types';

interface Scenario {
  id: string;
  name: string;
  vehicle_speed_mps: number;
  provenance_type: string;
  results_json?: {
    drag_force_wind_axis_n?: number;
    effective_cd?: number;
    aerodynamic_power_kw?: number;
  } | null;
}

interface Experiment {
  id: string;
  vehicle_id: string;
  title: string;
  description?: string | null;
  methodology: string;
  status: string;
  version_number: number;
  scenarios: Scenario[];
  created_at: string;
}

export function ExperimentManagerPage() {
  const { pushToast } = useUIStore();
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [title, setTitle] = useState('');
  const [vehicleId, setVehicleId] = useState('');
  const [methodology, setMethodology] = useState('theoretical');
  const [speedMps, setSpeedMps] = useState(30);
  const [windSpeedMps, setWindSpeedMps] = useState(0);
  const [loading, setLoading] = useState(true);

  async function loadAll() {
    setLoading(true);
    try {
      const [expRes, vehRes] = await Promise.all([
        apiClient.get<Experiment[]>('/experiments'),
        apiClient.get<{ items: Vehicle[] }>('/vehicles'),
      ]);
      setExperiments(expRes.data);
      setVehicles(vehRes.data.items);
      if (!vehicleId && vehRes.data.items.length > 0) {
        setVehicleId(vehRes.data.items[0].id);
      }
    } catch {
      pushToast({ type: 'error', title: 'Failed to load experiments' });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    if (!vehicleId) return;
    try {
      await apiClient.post('/experiments', {
        vehicle_id: vehicleId,
        title,
        methodology,
        initial_scenario: {
          name: 'Baseline Run',
          vehicle_speed_mps: Number(speedMps),
          wind_speed_mps: Number(windSpeedMps),
          compute_theoretical: true,
        },
      });
      setTitle('');
      pushToast({ type: 'success', title: 'Experiment created with theoretical baseline' });
      await loadAll();
    } catch {
      pushToast({ type: 'error', title: 'Failed to create experiment' });
    }
  }

  async function handleVersionClone(id: string) {
    try {
      await apiClient.post(`/experiments/${id}/versions`);
      pushToast({ type: 'success', title: 'Experiment version snapshot saved' });
      await loadAll();
    } catch {
      pushToast({ type: 'error', title: 'Could not version experiment' });
    }
  }

  async function handleGenerateReport(expId: string, format: 'pdf' | 'csv') {
    try {
      await apiClient.post('/reports', { experiment_id: expId, report_format: format });
      pushToast({ type: 'success', title: `${format.toUpperCase()} report generated`, message: 'Available in Reports tab.' });
    } catch {
      pushToast({ type: 'error', title: 'Report generation failed' });
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          Experiment Manager
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Organize reproducible aerodynamic investigations with versioned snapshots and scenario baselines.
        </p>
      </div>

      <form onSubmit={handleCreate} className="aero-panel grid gap-3 p-5 md:grid-cols-5 items-end">
        <div className="md:col-span-2">
          <label className="mb-1 block text-xs text-slate-400">Experiment Title</label>
          <input
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Highway 110 km/h Yaw Sweep"
            className="aero-input"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs text-slate-400">Vehicle</label>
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
        </div>
        <div>
          <label className="mb-1 block text-xs text-slate-400">Speed (m/s) / Wind (m/s)</label>
          <div className="flex gap-2">
            <input
              type="number"
              value={speedMps}
              onChange={(e) => setSpeedMps(Number(e.target.value))}
              className="aero-input"
            />
            <input
              type="number"
              value={windSpeedMps}
              onChange={(e) => setWindSpeedMps(Number(e.target.value))}
              className="aero-input"
            />
          </div>
        </div>
        <div>
          <label className="mb-1 block text-xs text-slate-400">Methodology</label>
          <div className="flex gap-2">
            <select
              value={methodology}
              onChange={(e) => setMethodology(e.target.value)}
              className="aero-input"
            >
              <option value="theoretical">Theoretical</option>
              <option value="cfd">CFD</option>
              <option value="wind_tunnel">Wind Tunnel</option>
              <option value="coast_down">Coast-Down</option>
            </select>
            <button type="submit" disabled={!vehicleId} className="aero-btn-primary shrink-0">
              <Plus size={15} /> Create
            </button>
          </div>
        </div>
      </form>

      {loading ? (
        <div className="aero-panel p-6 text-sm text-slate-400">Loading experiments...</div>
      ) : experiments.length === 0 ? (
        <div className="aero-panel p-8 text-center text-sm text-slate-400">
          No experiments recorded yet. Register a vehicle first, then create an experiment above.
        </div>
      ) : (
        <div className="space-y-3">
          {experiments.map((exp) => (
            <div key={exp.id} className="aero-panel p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-cyan-500/15 px-2 py-0.5 text-[11px] font-mono text-cyan-400">
                      v{exp.version_number}
                    </span>
                    <span className="text-xs font-mono uppercase text-slate-400">
                      {exp.methodology}
                    </span>
                  </div>
                  <h3 className="mt-1 text-lg font-semibold">{exp.title}</h3>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => void handleVersionClone(exp.id)}
                    className="aero-btn-secondary text-xs py-1.5"
                  >
                    <Copy size={14} /> Save Version
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleGenerateReport(exp.id, 'pdf')}
                    className="aero-btn-secondary text-xs py-1.5"
                  >
                    <FileText size={14} /> PDF Report
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleGenerateReport(exp.id, 'csv')}
                    className="aero-btn-secondary text-xs py-1.5"
                  >
                    CSV
                  </button>
                </div>
              </div>

              {exp.scenarios.length > 0 && (
                <div className="mt-3 grid gap-2 sm:grid-cols-3">
                  {exp.scenarios.map((sc) => (
                    <div
                      key={sc.id}
                      className="rounded-lg border border-slate-800 p-3 text-xs"
                    >
                      <div className="flex justify-between">
                        <span className="font-medium">{sc.name}</span>
                        <span className="font-mono text-cyan-400">{sc.provenance_type}</span>
                      </div>
                      <div className="mt-1 text-slate-400">
                        Speed: {sc.vehicle_speed_mps.toFixed(1)} m/s • Drag:{' '}
                        {sc.results_json?.drag_force_wind_axis_n?.toFixed(1) ?? 'N/A'} N • Power:{' '}
                        {sc.results_json?.aerodynamic_power_kw?.toFixed(2) ?? 'N/A'} kW
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
