import { ChangeEvent, FormEvent, useEffect, useState } from 'react';
import { Copy, Plus, Search, Trash2, Upload, Box } from 'lucide-react';
import { Link } from 'react-router-dom';
import { apiClient } from '../services/api';
import { useUIStore } from '../store/uiStore';
import type { Vehicle, VehicleCategory } from '../types';

const CATEGORIES: VehicleCategory[] = [
  'Sedan',
  'SUV',
  'Hatchback',
  'Sports car',
  'Electric vehicle',
  'Pickup truck',
  'Commercial vehicle',
  'Racing vehicle',
];

const DEFAULT_FORM = {
  manufacturer: '',
  model: '',
  year: 2025,
  category: 'Sedan' as VehicleCategory,
  description: '',
  mass_kg: 1650,
  length_m: 4.65,
  width_m: 1.85,
  height_m: 1.44,
  frontal_area_m2: 2.28,
  reference_cd: 0.26,
  ground_clearance_m: 0.14,
  wheel_diameter_m: 0.66,
  tire_width_m: 0.235,
  underbody_config: 'flat_undertray',
};

export function VehicleLibraryPage() {
  const { pushToast } = useUIStore();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState(DEFAULT_FORM);
  const [submitting, setSubmitting] = useState(false);

  async function fetchVehicles() {
    setLoading(true);
    try {
      const res = await apiClient.get<{ items: Vehicle[] }>('/vehicles', {
        params: {
          q: search || undefined,
          category: categoryFilter || undefined,
        },
      });
      setVehicles(res.data.items);
    } catch {
      pushToast({ type: 'error', title: 'Failed to load vehicle library' });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void fetchVehicles();
  }, [categoryFilter]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await apiClient.post('/vehicles', {
        manufacturer: form.manufacturer,
        model: form.model,
        year: Number(form.year),
        category: form.category,
        description: form.description || null,
        specs: {
          mass_kg: Number(form.mass_kg),
          length_m: Number(form.length_m),
          width_m: Number(form.width_m),
          height_m: Number(form.height_m),
          frontal_area_m2: Number(form.frontal_area_m2),
          reference_cd: form.reference_cd ? Number(form.reference_cd) : null,
          ground_clearance_m: Number(form.ground_clearance_m),
          wheel_diameter_m: Number(form.wheel_diameter_m),
          tire_width_m: Number(form.tire_width_m),
          underbody_config: form.underbody_config,
        },
      });
      pushToast({ type: 'success', title: 'Vehicle registered' });
      setShowModal(false);
      setForm(DEFAULT_FORM);
      await fetchVehicles();
    } catch {
      pushToast({ type: 'error', title: 'Could not create vehicle' });
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDuplicate(id: string) {
    try {
      await apiClient.post(`/vehicles/${id}/duplicate`);
      pushToast({ type: 'success', title: 'Vehicle configuration duplicated' });
      await fetchVehicles();
    } catch {
      pushToast({ type: 'error', title: 'Duplication failed' });
    }
  }

  async function handleDelete(id: string) {
    try {
      await apiClient.delete(`/vehicles/${id}`);
      pushToast({ type: 'info', title: 'Vehicle deleted' });
      await fetchVehicles();
    } catch {
      pushToast({ type: 'error', title: 'Delete failed (requires Engineer/Admin role)' });
    }
  }

  async function handleGeometryUpload(vehicleId: string, e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const data = new FormData();
    data.append('file', file);
    try {
      await apiClient.post(`/vehicles/${vehicleId}/geometry`, data, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      pushToast({ type: 'success', title: '3D geometry uploaded & validated', message: file.name });
      await fetchVehicles();
    } catch {
      pushToast({ type: 'error', title: 'Geometry validation failed' });
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
            Vehicle Library
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Manage registered vehicles, physical specifications, design versions, and CAD geometries.
          </p>
        </div>
        <button type="button" onClick={() => setShowModal(true)} className="aero-btn-primary">
          <Plus size={16} /> Register Vehicle
        </button>
      </div>

      <div className="aero-panel flex flex-wrap items-center gap-3 p-4">
        <div className="relative flex-1 min-w-[220px]">
          <Search size={15} className="absolute left-3 top-2.5 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && void fetchVehicles()}
            placeholder="Search manufacturer, model..."
            className="aero-input pl-9"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="aero-input w-48"
        >
          <option value="">All Categories</option>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <button type="button" onClick={() => void fetchVehicles()} className="aero-btn-secondary">
          Apply Filter
        </button>
      </div>

      {loading ? (
        <div className="aero-panel p-6 text-sm text-slate-400">Loading vehicles...</div>
      ) : vehicles.length === 0 ? (
        <div className="aero-panel p-8 text-center">
          <p className="text-sm text-slate-400">
            No vehicles registered yet in this organization. Add a vehicle to start aerodynamic testing.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {vehicles.map((v) => (
            <div key={v.id} className="aero-panel flex flex-col justify-between p-5">
              <div>
                <div className="flex items-start justify-between">
                  <div>
                    <span className="rounded bg-cyan-500/15 px-2 py-0.5 text-[11px] font-mono text-cyan-400">
                      {v.category}
                    </span>
                    <h3 className="mt-2 text-lg font-semibold">
                      {v.year} {v.manufacturer} {v.model}
                    </h3>
                  </div>
                </div>

                {v.specs && (
                  <div className="mt-4 grid grid-cols-2 gap-2 text-xs text-slate-400">
                    <div>Frontal Area: {v.specs.frontal_area_m2} m²</div>
                    <div>Ref Cd: {v.specs.reference_cd ?? 'Unknown'}</div>
                    <div>Mass: {v.specs.mass_kg} kg</div>
                    <div>
                      L×W×H: {v.specs.length_m}×{v.specs.width_m}×{v.specs.height_m} m
                    </div>
                  </div>
                )}

                <div className="mt-3 text-xs font-mono text-slate-400">
                  CAD files: {v.geometries.length} • Versions: {v.versions.length}
                </div>
              </div>

              <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-slate-800 pt-3">
                <Link to={`/studio-3d?vehicleId=${v.id}`} className="aero-btn-secondary text-xs py-1.5 px-2.5">
                  <Box size={14} /> 3D Studio
                </Link>
                <label className="aero-btn-secondary cursor-pointer text-xs py-1.5 px-2.5">
                  <Upload size={14} /> Upload CAD
                  <input
                    type="file"
                    accept=".stl,.obj,.glb,.gltf,.step,.stp"
                    className="hidden"
                    onChange={(e) => void handleGeometryUpload(v.id, e)}
                  />
                </label>
                <button
                  type="button"
                  onClick={() => void handleDuplicate(v.id)}
                  title="Duplicate configuration"
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-navy-800 hover:text-cyan-400"
                >
                  <Copy size={15} />
                </button>
                <button
                  type="button"
                  onClick={() => void handleDelete(v.id)}
                  title="Delete vehicle"
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-red-500/10 hover:text-red-400"
                >
                  <Trash2 size={15} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleCreate}
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-800 bg-navy-900 p-6 space-y-4"
          >
            <h2 className="text-lg font-semibold">Register New Vehicle</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <input
                required
                placeholder="Manufacturer"
                value={form.manufacturer}
                onChange={(e) => setForm({ ...form, manufacturer: e.target.value })}
                className="aero-input"
              />
              <input
                required
                placeholder="Model"
                value={form.model}
                onChange={(e) => setForm({ ...form, model: e.target.value })}
                className="aero-input"
              />
              <input
                type="number"
                required
                value={form.year}
                onChange={(e) => setForm({ ...form, year: Number(e.target.value) })}
                className="aero-input"
              />
              <select
                value={form.category}
                onChange={(e) =>
                  setForm({ ...form, category: e.target.value as VehicleCategory })
                }
                className="aero-input"
              >
                {CATEGORIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <div>
                <label className="text-[11px] text-slate-400">Mass (kg)</label>
                <input
                  type="number"
                  step="any"
                  value={form.mass_kg}
                  onChange={(e) => setForm({ ...form, mass_kg: Number(e.target.value) })}
                  className="aero-input"
                />
              </div>
              <div>
                <label className="text-[11px] text-slate-400">Frontal Area (m²)</label>
                <input
                  type="number"
                  step="any"
                  value={form.frontal_area_m2}
                  onChange={(e) => setForm({ ...form, frontal_area_m2: Number(e.target.value) })}
                  className="aero-input"
                />
              </div>
              <div>
                <label className="text-[11px] text-slate-400">Length (m)</label>
                <input
                  type="number"
                  step="any"
                  value={form.length_m}
                  onChange={(e) => setForm({ ...form, length_m: Number(e.target.value) })}
                  className="aero-input"
                />
              </div>
              <div>
                <label className="text-[11px] text-slate-400">Width (m)</label>
                <input
                  type="number"
                  step="any"
                  value={form.width_m}
                  onChange={(e) => setForm({ ...form, width_m: Number(e.target.value) })}
                  className="aero-input"
                />
              </div>
              <div>
                <label className="text-[11px] text-slate-400">Height (m)</label>
                <input
                  type="number"
                  step="any"
                  value={form.height_m}
                  onChange={(e) => setForm({ ...form, height_m: Number(e.target.value) })}
                  className="aero-input"
                />
              </div>
              <div>
                <label className="text-[11px] text-slate-400">Reference Cd (optional)</label>
                <input
                  type="number"
                  step="0.001"
                  value={form.reference_cd}
                  onChange={(e) => setForm({ ...form, reference_cd: Number(e.target.value) })}
                  className="aero-input"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowModal(false)} className="aero-btn-secondary">
                Cancel
              </button>
              <button type="submit" disabled={submitting} className="aero-btn-primary">
                {submitting ? 'Saving...' : 'Save Vehicle'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
