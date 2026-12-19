import { FormEvent, useEffect, useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiClient } from '../services/api';
import { useUIStore } from '../store/uiStore';
import type { Vehicle } from '../types';

interface DragCalcResponse {
  provenance_type: string;
  atmosphere: {
    air_density_kg_m3: number;
    pressure_pa: number;
    kinematic_viscosity_m2_s: number;
    method: string;
  };
  result: {
    vehicle_speed_mps: number;
    vehicle_speed_kmh: number;
    relative_air_speed_mps: number;
    relative_air_speed_kmh: number;
    yaw_angle_deg: number;
    dynamic_pressure_pa: number;
    zero_yaw_cd: number;
    effective_cd: number;
    drag_force_wind_axis_n: number;
    longitudinal_force_n: number;
    side_force_n: number;
    drag_force_kn: number;
    aerodynamic_power_w: number;
    aerodynamic_power_kw: number;
    energy_1h_kwh: number;
    coordinate_convention: string;
  };
  speed_sweep: Array<{
    speed_kmh: number;
    drag_force_n: number;
    power_kw: number;
    yaw_angle_deg: number;
  }>;
}

export function DragCalculatorPage() {
  const { pushToast } = useUIStore();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [selectedVehicleId, setSelectedVehicleId] = useState('');
  const [speedKmh, setSpeedKmh] = useState(110);
  const [windSpeedMps, setWindSpeedMps] = useState(4);
  const [windDirDeg, setWindDirDeg] = useState(0);
  const [tempC, setTempC] = useState(20);
  const [pressurePa, setPressurePa] = useState(101325);
  const [humidityPct, setHumidityPct] = useState(50);
  const [frontalArea, setFrontalArea] = useState(2.25);
  const [cd, setCd] = useState(0.28);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [output, setOutput] = useState<DragCalcResponse | null>(null);

  useEffect(() => {
    apiClient
      .get<{ items: Vehicle[] }>('/vehicles')
      .then((res) => setVehicles(res.data.items))
      .catch(() => {});
  }, []);

  function onVehicleSelect(id: string) {
    setSelectedVehicleId(id);
    const v = vehicles.find((item) => item.id === id);
    if (v?.specs) {
      setFrontalArea(v.specs.frontal_area_m2);
      if (v.specs.reference_cd) setCd(v.specs.reference_cd);
    }
  }

  async function handleCalculate(e: FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.post<DragCalcResponse>('/physics/calculate', {
        vehicle_speed_kmh: Number(speedKmh),
        wind_speed_mps: Number(windSpeedMps),
        wind_direction_deg: Number(windDirDeg),
        temperature_c: Number(tempC),
        pressure_pa: Number(pressurePa),
        relative_humidity_pct: Number(humidityPct),
        frontal_area_m2: Number(frontalArea),
        cd: Number(cd),
      });
      setOutput(res.data);
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ||
        'Physics calculation failed.';
      setError(msg);
      pushToast({ type: 'error', title: 'Calculation error', message: msg });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          Aerodynamic Drag Calculator
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Real-time analytical physics solver (Fd = ½·ρ·Cd(ψ)·A·Vr²) with moist-air density and vector wind decomposition.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <form onSubmit={handleCalculate} className="aero-panel space-y-4 p-5 lg:col-span-5">
          <h2 className="text-base font-semibold">Input Parameters</h2>

          <div>
            <label className="mb-1 block text-xs text-slate-400">
              Vehicle Preset (Optional)
            </label>
            <select
              value={selectedVehicleId}
              onChange={(e) => onVehicleSelect(e.target.value)}
              className="aero-input"
            >
              <option value="">Custom vehicle parameters</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.year} {v.manufacturer} {v.model}
                </option>
              ))}
            </select>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Vehicle Speed (km/h)</label>
              <input
                type="number"
                step="any"
                min={0}
                max={600}
                required
                value={speedKmh}
                onChange={(e) => setSpeedKmh(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Wind Speed (m/s)</label>
              <input
                type="number"
                step="any"
                min={0}
                max={100}
                required
                value={windSpeedMps}
                onChange={(e) => setWindSpeedMps(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">
                Wind Direction (0° Head, 90° Cross, 180° Tail)
              </label>
              <input
                type="number"
                step="any"
                min={0}
                max={360}
                required
                value={windDirDeg}
                onChange={(e) => setWindDirDeg(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Temperature (°C)</label>
              <input
                type="number"
                step="any"
                min={-80}
                max={70}
                required
                value={tempC}
                onChange={(e) => setTempC(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Pressure (Pa)</label>
              <input
                type="number"
                step="any"
                min={1000}
                max={200000}
                required
                value={pressurePa}
                onChange={(e) => setPressurePa(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Humidity (%)</label>
              <input
                type="number"
                step="any"
                min={0}
                max={100}
                required
                value={humidityPct}
                onChange={(e) => setHumidityPct(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Frontal Area A (m²)</label>
              <input
                type="number"
                step="0.01"
                min={0.1}
                required
                value={frontalArea}
                onChange={(e) => setFrontalArea(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Zero-Yaw Cd</label>
              <input
                type="number"
                step="0.001"
                min={0.05}
                required
                value={cd}
                onChange={(e) => setCd(Number(e.target.value))}
                className="aero-input"
              />
            </div>
          </div>

          {error && <div className="text-xs text-red-400">{error}</div>}

          <button type="submit" disabled={loading} className="aero-btn-primary w-full">
            {loading ? 'Calculating...' : 'Calculate Aerodynamic Drag'}
          </button>
        </form>

        <div className="space-y-4 lg:col-span-7">
          {!output ? (
            <div className="aero-panel flex h-full min-h-[300px] items-center justify-center p-8 text-center text-sm text-slate-400">
              Configure speed, wind, and atmospheric parameters on the left and click Calculate to run the physics API.
            </div>
          ) : (
            <>
              <div className="aero-panel p-5">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-semibold">Calculated Results</h2>
                  <span className="rounded bg-blue-500/15 px-2 py-0.5 text-[11px] font-mono text-cyan-400">
                    {output.provenance_type}
                  </span>
                </div>

                <div className="mt-4 grid gap-3 sm:grid-cols-3">
                  <div className="rounded-lg border border-slate-800 p-3">
                    <div className="text-[11px] text-slate-400">Drag Force (Wind Axis)</div>
                    <div className="mt-1 text-xl font-semibold font-mono text-cyan-400">
                      {output.result.drag_force_wind_axis_n.toFixed(1)} N
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {output.result.drag_force_kn.toFixed(3)} kN
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-800 p-3">
                    <div className="text-[11px] text-slate-400">Aerodynamic Power</div>
                    <div className="mt-1 text-xl font-semibold font-mono text-cyan-400">
                      {output.result.aerodynamic_power_kw.toFixed(2)} kW
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {output.result.aerodynamic_power_w.toFixed(0)} W ({output.result.energy_1h_kwh.toFixed(2)} kWh/h)
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-800 p-3">
                    <div className="text-[11px] text-slate-400">Relative Air Speed</div>
                    <div className="mt-1 text-xl font-semibold font-mono">
                      {output.result.relative_air_speed_mps.toFixed(2)} m/s
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {output.result.relative_air_speed_kmh.toFixed(1)} km/h
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-800 p-3">
                    <div className="text-[11px] text-slate-400">Dynamic Pressure (q)</div>
                    <div className="mt-1 text-base font-semibold font-mono">
                      {output.result.dynamic_pressure_pa.toFixed(1)} Pa
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-800 p-3">
                    <div className="text-[11px] text-slate-400">Air Density (ρ)</div>
                    <div className="mt-1 text-base font-semibold font-mono">
                      {output.atmosphere.air_density_kg_m3.toFixed(4)} kg/m³
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-800 p-3">
                    <div className="text-[11px] text-slate-400">Yaw Angle / Eff. Cd</div>
                    <div className="mt-1 text-base font-semibold font-mono">
                      {output.result.yaw_angle_deg.toFixed(2)}° / {output.result.effective_cd.toFixed(3)}
                    </div>
                  </div>
                </div>
              </div>

              <div className="aero-panel p-5">
                <h3 className="mb-3 text-sm font-semibold">Drag Force vs Speed Sweep</h3>
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={output.speed_sweep}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="speed_kmh" stroke="#94a3b8" unit=" km/h" />
                      <YAxis stroke="#94a3b8" unit=" N" />
                      <Tooltip
                        contentStyle={{ backgroundColor: '#0b1120', borderColor: '#1e293b' }}
                      />
                      <Line
                        type="monotone"
                        dataKey="drag_force_n"
                        stroke="#22d3ee"
                        strokeWidth={2}
                        dot={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
