import { FormEvent, useEffect, useState } from 'react';
import { Download, Pause, Play, Plus, Square } from 'lucide-react';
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

interface SensorDevice {
  id: string;
  name: string;
  sensor_type: string;
  unit: string;
  mqtt_topic: string;
  sampling_hz: number;
  status: string;
}

interface TestSession {
  id: string;
  name: string;
  methodology: string;
  status: string;
}

interface TelemetryRecord {
  id: string;
  recorded_at: string;
  raw_value: number;
  calibrated_value: number;
  unit: string;
  is_anomaly: boolean;
  anomaly_reason?: string | null;
}

export function LiveTestingPage() {
  const { pushToast } = useUIStore();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [sensors, setSensors] = useState<SensorDevice[]>([]);
  const [sessions, setSessions] = useState<TestSession[]>([]);
  const [selectedSessionId, setSelectedSessionId] = useState('');
  const [records, setRecords] = useState<TelemetryRecord[]>([]);
  const [warning, setWarning] = useState<string | null>(null);

  const [sensorName, setSensorName] = useState('');
  const [sensorType, setSensorType] = useState('anemometer');
  const [sensorUnit, setSensorUnit] = useState('m/s');
  const [mqttTopic, setMqttTopic] = useState('aerosim/telemetry/wind_1');

  const [sessionName, setSessionName] = useState('');
  const [sessionVehicleId, setSessionVehicleId] = useState('');
  const [methodology, setMethodology] = useState<'wind_tunnel' | 'coast_down' | 'on_road'>('wind_tunnel');

  const [ingestSensorId, setIngestSensorId] = useState('');
  const [ingestRaw, setIngestRaw] = useState(12.4);

  async function loadAll() {
    try {
      const [vRes, dRes, sRes] = await Promise.all([
        apiClient.get<{ items: Vehicle[] }>('/vehicles'),
        apiClient.get<SensorDevice[]>('/sensors/devices'),
        apiClient.get<TestSession[]>('/sensors/sessions'),
      ]);
      setVehicles(vRes.data.items);
      setSensors(dRes.data);
      setSessions(sRes.data);
      if (!sessionVehicleId && vRes.data.items.length > 0) setSessionVehicleId(vRes.data.items[0].id);
      if (!ingestSensorId && dRes.data.length > 0) setIngestSensorId(dRes.data[0].id);
      if (!selectedSessionId && sRes.data.length > 0) setSelectedSessionId(sRes.data[0].id);
    } catch {
      // Handled gracefully
    }
  }

  async function loadSessionTelemetry(sessId: string) {
    if (!sessId) return;
    try {
      const res = await apiClient.get<{
        session: { direct_force_warning?: string | null };
        records: TelemetryRecord[];
      }>(`/telemetry/${sessId}`);
      setRecords(res.data.records);
      setWarning(res.data.session.direct_force_warning || null);
    } catch {
      // Handled gracefully
    }
  }

  useEffect(() => {
    void loadAll();
  }, []);

  useEffect(() => {
    if (selectedSessionId) void loadSessionTelemetry(selectedSessionId);
  }, [selectedSessionId]);

  async function handleRegisterSensor(e: FormEvent) {
    e.preventDefault();
    try {
      await apiClient.post('/sensors/devices', {
        name: sensorName,
        sensor_type: sensorType,
        unit: sensorUnit,
        mqtt_topic: mqttTopic,
      });
      setSensorName('');
      pushToast({ type: 'success', title: 'Sensor registered' });
      await loadAll();
    } catch {
      pushToast({ type: 'error', title: 'Failed to register sensor' });
    }
  }

  async function handleCreateSession(e: FormEvent) {
    e.preventDefault();
    if (!sessionVehicleId) return;
    try {
      const res = await apiClient.post<TestSession>('/sensors/sessions', {
        vehicle_id: sessionVehicleId,
        name: sessionName,
        methodology,
      });
      setSessionName('');
      setSelectedSessionId(res.data.id);
      pushToast({ type: 'success', title: 'Test session created' });
      await loadAll();
    } catch {
      pushToast({ type: 'error', title: 'Failed to create test session' });
    }
  }

  async function handleSessionState(action: 'start' | 'pause' | 'resume' | 'stop') {
    if (!selectedSessionId) return;
    await apiClient.post(`/sensors/sessions/${selectedSessionId}/state`, { action });
    await loadAll();
  }

  async function handleIngestSample(e: FormEvent) {
    e.preventDefault();
    if (!selectedSessionId || !ingestSensorId) return;
    await apiClient.post('/telemetry', {
      session_id: selectedSessionId,
      sensor_id: ingestSensorId,
      raw_value: Number(ingestRaw),
    });
    await loadSessionTelemetry(selectedSessionId);
  }

  async function handleExportCsv() {
    if (!selectedSessionId) return;
    const res = await apiClient.get<Blob>(`/telemetry/${selectedSessionId}/export-csv`, {
      responseType: 'blob',
    });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `telemetry_${selectedSessionId}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          Real-World Testing & MQTT Telemetry
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Register calibrated sensors, manage wind-tunnel / coast-down / on-road sessions, and monitor live anomalies.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handleRegisterSensor} className="aero-panel space-y-3 p-5">
          <h2 className="text-base font-semibold">Register Sensor</h2>
          <div className="grid grid-cols-2 gap-2">
            <input
              required
              placeholder="Sensor name"
              value={sensorName}
              onChange={(e) => setSensorName(e.target.value)}
              className="aero-input"
            />
            <select
              value={sensorType}
              onChange={(e) => setSensorType(e.target.value)}
              className="aero-input"
            >
              <option value="anemometer">Anemometer</option>
              <option value="gps_gnss">GPS / GNSS</option>
              <option value="load_cell">Load Cell</option>
              <option value="wind_tunnel_balance">Wind Tunnel Balance</option>
              <option value="temperature">Temperature</option>
              <option value="barometric_pressure">Barometric Pressure</option>
              <option value="differential_pressure">Differential Pressure</option>
              <option value="imu">IMU</option>
              <option value="wheel_speed">Wheel Speed</option>
            </select>
            <input
              required
              placeholder="Unit (e.g. m/s, N)"
              value={sensorUnit}
              onChange={(e) => setSensorUnit(e.target.value)}
              className="aero-input"
            />
            <input
              required
              placeholder="MQTT Topic"
              value={mqttTopic}
              onChange={(e) => setMqttTopic(e.target.value)}
              className="aero-input"
            />
          </div>
          <button type="submit" className="aero-btn-primary">
            <Plus size={15} /> Register Sensor
          </button>

          <div className="mt-3 space-y-1.5 text-xs">
            {sensors.map((s) => (
              <div key={s.id} className="flex justify-between rounded border border-slate-800 px-3 py-1.5">
                <span>
                  {s.name} ({s.sensor_type})
                </span>
                <span className="font-mono text-cyan-400">{s.status}</span>
              </div>
            ))}
          </div>
        </form>

        <form onSubmit={handleCreateSession} className="aero-panel space-y-3 p-5">
          <h2 className="text-base font-semibold">Testing Session Controls</h2>
          <div className="grid grid-cols-2 gap-2">
            <input
              required
              placeholder="Session name"
              value={sessionName}
              onChange={(e) => setSessionName(e.target.value)}
              className="aero-input"
            />
            <select
              required
              value={sessionVehicleId}
              onChange={(e) => setSessionVehicleId(e.target.value)}
              className="aero-input"
            >
              <option value="">Select vehicle</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.year} {v.manufacturer} {v.model}
                </option>
              ))}
            </select>
            <select
              value={methodology}
              onChange={(e) =>
                setMethodology(e.target.value as 'wind_tunnel' | 'coast_down' | 'on_road')
              }
              className="aero-input"
            >
              <option value="wind_tunnel">Wind Tunnel Testing</option>
              <option value="coast_down">Coast-Down Testing</option>
              <option value="on_road">On-Road Telemetry</option>
            </select>
            <button type="submit" disabled={!sessionVehicleId} className="aero-btn-primary">
              Create Session
            </button>
          </div>

          {sessions.length > 0 && (
            <div className="space-y-3 border-t border-slate-800 pt-3">
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={selectedSessionId}
                  onChange={(e) => setSelectedSessionId(e.target.value)}
                  className="aero-input flex-1"
                >
                  {sessions.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} [{s.methodology} • {s.status}]
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => void handleSessionState('start')}
                  className="aero-btn-secondary py-1.5 text-xs"
                >
                  <Play size={13} /> Start
                </button>
                <button
                  type="button"
                  onClick={() => void handleSessionState('pause')}
                  className="aero-btn-secondary py-1.5 text-xs"
                >
                  <Pause size={13} /> Pause
                </button>
                <button
                  type="button"
                  onClick={() => void handleSessionState('stop')}
                  className="aero-btn-secondary py-1.5 text-xs"
                >
                  <Square size={13} /> Stop
                </button>
                <button
                  type="button"
                  onClick={() => void handleExportCsv()}
                  className="aero-btn-secondary py-1.5 text-xs"
                >
                  <Download size={13} /> CSV
                </button>
              </div>
            </div>
          )}
        </form>
      </div>

      {warning && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-3 text-xs text-amber-200">
          {warning}
        </div>
      )}

      <div className="aero-panel p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold">Telemetry Stream & Calibration Ingestion</h2>
          <form onSubmit={handleIngestSample} className="flex items-center gap-2">
            <select
              value={ingestSensorId}
              onChange={(e) => setIngestSensorId(e.target.value)}
              className="aero-input w-48"
            >
              <option value="">Select sensor</option>
              {sensors.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.unit})
                </option>
              ))}
            </select>
            <input
              type="number"
              step="any"
              value={ingestRaw}
              onChange={(e) => setIngestRaw(Number(e.target.value))}
              className="aero-input w-28"
            />
            <button type="submit" disabled={!selectedSessionId || !ingestSensorId} className="aero-btn-primary text-xs">
              Record Sample
            </button>
          </form>
        </div>

        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={records}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="recorded_at" stroke="#94a3b8" hide />
              <YAxis stroke="#94a3b8" />
              <Tooltip contentStyle={{ backgroundColor: '#0b1120', borderColor: '#1e293b' }} />
              <Line type="monotone" dataKey="calibrated_value" name="Calibrated Value" stroke="#22d3ee" dot />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
