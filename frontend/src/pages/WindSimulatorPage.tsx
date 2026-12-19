import { Grid, OrbitControls } from '@react-three/drei';
import { Canvas } from '@react-three/fiber';
import { useEffect, useMemo, useState } from 'react';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import * as THREE from 'three';
import { apiClient } from '../services/api';

function WindVectorScene({
  windSpeedMps,
  windDirectionDeg,
  vehicleSpeedMps,
}: {
  windSpeedMps: number;
  windDirectionDeg: number;
  vehicleSpeedMps: number;
}) {
  const arrowDir = useMemo(() => {
    const rad = (windDirectionDeg * Math.PI) / 180;
    // Wind blows FROM theta_w -> velocity vector (-cos, 0, -sin) in Three.js XZ plane
    return new THREE.Vector3(-Math.cos(rad), 0, -Math.sin(rad)).normalize();
  }, [windDirectionDeg]);

  const relDir = useMemo(() => {
    const rad = (windDirectionDeg * Math.PI) / 180;
    const vx = vehicleSpeedMps + windSpeedMps * Math.cos(rad);
    const vz = windSpeedMps * Math.sin(rad);
    return new THREE.Vector3(-vx, 0, -vz).normalize();
  }, [vehicleSpeedMps, windSpeedMps, windDirectionDeg]);

  const arrowOffsets: [number, number, number][] = [
    [0, 0.9, 0],
    [0, 1.5, -1.5],
    [0, 1.5, 1.5],
    [2.5, 1.0, -1.2],
    [2.5, 1.0, 1.2],
  ];

  return (
    <Canvas camera={{ position: [6.5, 4.5, 6.5], fov: 45 }}>
      <color attach="background" args={['#070b14']} />
      <ambientLight intensity={0.65} />
      <directionalLight position={[6, 10, 4]} intensity={1.1} />
      <Grid args={[20, 20]} cellColor="#1e293b" sectionColor="#334155" />

      {/* Simplified vehicle body aligned along +X */}
      <mesh position={[0, 0.65, 0]}>
        <boxGeometry args={[4.4, 0.9, 1.85]} />
        <meshStandardMaterial color="#0284c7" metalness={0.4} roughness={0.4} />
      </mesh>
      <mesh position={[-0.2, 1.3, 0]}>
        <boxGeometry args={[2.1, 0.65, 1.55]} />
        <meshStandardMaterial color="#38bdf8" metalness={0.3} roughness={0.3} />
      </mesh>

      {/* Ambient wind vector arrows (cyan) */}
      {windSpeedMps > 0.1 &&
        arrowOffsets.map((origin, idx) => (
          <arrowHelper
            key={idx}
            args={[
              arrowDir,
              new THREE.Vector3(...origin).sub(arrowDir.clone().multiplyScalar(2.8)),
              Math.min(4.5, 1.2 + windSpeedMps * 0.12),
              0x22d3ee,
              0.45,
              0.25,
            ]}
          />
        ))}

      {/* Resultant relative airflow arrow (amber) */}
      <arrowHelper
        args={[relDir, new THREE.Vector3(3.4, 2.2, 0), 3.0, 0xf59e0b, 0.5, 0.28]}
      />

      <OrbitControls makeDefault />
    </Canvas>
  );
}

export function WindSimulatorPage() {
  const [vehicleSpeedMps, setVehicleSpeedMps] = useState(28);
  const [windSpeedMps, setWindSpeedMps] = useState(6);
  const [windDirectionDeg, setWindDirectionDeg] = useState(30);
  const [gustIntensityMps, setGustIntensityMps] = useState(2.5);
  const [mode, setMode] = useState<'constant' | 'dynamic'>('dynamic');
  const [tempC, setTempC] = useState(20);
  const [humidityPct, setHumidityPct] = useState(50);
  const [altitudeM, setAltitudeM] = useState(0);
  const [airDensity, setAirDensity] = useState(1.204);
  const [samples, setSamples] = useState<
    Array<{
      time_s: number;
      wind_speed_mps: number;
      relative_air_speed_mps: number;
      drag_force_n: number;
      side_force_n: number;
      yaw_angle_deg: number;
    }>
  >([]);

  useEffect(() => {
    apiClient
      .post<{ air_density_kg_m3: number }>('/physics/air-density', {
        temperature_c: tempC,
        relative_humidity_pct: humidityPct,
        altitude_m: altitudeM,
      })
      .then((res) => setAirDensity(res.data.air_density_kg_m3))
      .catch(() => {});
  }, [tempC, humidityPct, altitudeM]);

  async function runProfile() {
    try {
      const res = await apiClient.post<{ samples: typeof samples }>(
        '/physics/wind-analysis',
        {
          vehicle_speed_mps: vehicleSpeedMps,
          frontal_area_m2: 2.25,
          cd: 0.28,
          air_density_kg_m3: airDensity,
          base_wind_speed_mps: windSpeedMps,
          base_wind_direction_deg: windDirectionDeg,
          gust_intensity_mps: gustIntensityMps,
          mode,
          duration_s: 30,
        },
      );
      setSamples(res.data.samples);
    } catch {
      // Handled gracefully
    }
  }

  useEffect(() => {
    void runProfile();
  }, [vehicleSpeedMps, windSpeedMps, windDirectionDeg, gustIntensityMps, mode, airDensity]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          Wind & Environment Simulator
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          3D wind vector visualization (cyan = ambient wind, amber = resultant relative airflow) synchronized with atmospheric density.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <div className="aero-panel space-y-4 p-5 lg:col-span-4">
          <div className="flex flex-wrap gap-1.5">
            {[
              { label: 'Headwind (0°)', deg: 0 },
              { label: 'Crosswind (90°)', deg: 90 },
              { label: 'Tailwind (180°)', deg: 180 },
            ].map((p) => (
              <button
                key={p.label}
                type="button"
                onClick={() => setWindDirectionDeg(p.deg)}
                className="aero-btn-secondary px-2.5 py-1 text-xs"
              >
                {p.label}
              </button>
            ))}
          </div>

          <div>
            <label className="text-xs text-slate-400">
              Vehicle Speed: {vehicleSpeedMps} m/s ({(vehicleSpeedMps * 3.6).toFixed(0)} km/h)
            </label>
            <input
              type="range"
              min={5}
              max={70}
              value={vehicleSpeedMps}
              onChange={(e) => setVehicleSpeedMps(Number(e.target.value))}
              className="w-full"
            />
          </div>

          <div>
            <label className="text-xs text-slate-400">Wind Speed: {windSpeedMps} m/s</label>
            <input
              type="range"
              min={0}
              max={30}
              step={0.5}
              value={windSpeedMps}
              onChange={(e) => setWindSpeedMps(Number(e.target.value))}
              className="w-full"
            />
          </div>

          <div>
            <label className="text-xs text-slate-400">
              Wind Bearing: {windDirectionDeg}°
            </label>
            <input
              type="range"
              min={0}
              max={359}
              value={windDirectionDeg}
              onChange={(e) => setWindDirectionDeg(Number(e.target.value))}
              className="w-full"
            />
          </div>

          <div>
            <label className="text-xs text-slate-400">
              Gust Intensity: {gustIntensityMps} m/s
            </label>
            <input
              type="range"
              min={0}
              max={15}
              step={0.5}
              value={gustIntensityMps}
              onChange={(e) => setGustIntensityMps(Number(e.target.value))}
              className="w-full"
            />
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="text-[11px] text-slate-400">Temp (°C)</label>
              <input
                type="number"
                value={tempC}
                onChange={(e) => setTempC(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Altitude (m)</label>
              <input
                type="number"
                value={altitudeM}
                onChange={(e) => setAltitudeM(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Humidity (%)</label>
              <input
                type="number"
                value={humidityPct}
                onChange={(e) => setHumidityPct(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Mode</label>
              <select
                value={mode}
                onChange={(e) => setMode(e.target.value as 'constant' | 'dynamic')}
                className="aero-input"
              >
                <option value="constant">Constant</option>
                <option value="dynamic">Dynamic Gust</option>
              </select>
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 p-3 text-xs font-mono">
            Computed Moist Air Density: <span className="text-cyan-400">{airDensity.toFixed(4)} kg/m³</span>
          </div>
        </div>

        <div className="space-y-4 lg:col-span-8">
          <div className="h-[340px] overflow-hidden rounded-xl border border-slate-800">
            <WindVectorScene
              windSpeedMps={windSpeedMps}
              windDirectionDeg={windDirectionDeg}
              vehicleSpeedMps={vehicleSpeedMps}
            />
          </div>

          <div className="aero-panel p-4">
            <h3 className="mb-2 text-sm font-semibold">Time-Domain Drag & Side Force Response</h3>
            <div className="h-48 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={samples}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="time_s" stroke="#94a3b8" unit="s" />
                  <YAxis stroke="#94a3b8" unit=" N" />
                  <Tooltip contentStyle={{ backgroundColor: '#0b1120', borderColor: '#1e293b' }} />
                  <Line type="monotone" dataKey="drag_force_n" name="Drag Force (N)" stroke="#22d3ee" dot={false} />
                  <Line type="monotone" dataKey="side_force_n" name="Side Force (N)" stroke="#f59e0b" dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
