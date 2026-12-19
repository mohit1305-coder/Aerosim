import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiClient } from '../services/api';

interface CompareResponse {
  vehicle_series: string[];
  speed_curves: Array<Record<string, number>>;
  yaw_curves: Array<{
    wind_yaw_proxy_deg: number;
    effective_cd: number;
    side_force_n: number;
  }>;
  three_way_records: Array<{
    label: string;
    provenance: string;
    cd: number | null;
    drag_force_n: number | null;
    lift_force_n: number | null;
    validated: boolean;
  }>;
  missing_or_non_comparable_notes: string[];
}

const COLORS = ['#22d3ee', '#3b82f6', '#f59e0b', '#10b981', '#ec4899'];

export function ComparisonStudioPage() {
  const [data, setData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient
      .get<CompareResponse>('/analytics/compare')
      .then((res) => setData(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="aero-panel p-6 text-sm text-slate-400">Loading comparison data...</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          Three-Way Comparison Studio
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Compare theoretical vehicle curves, OpenFOAM CFD results, experimental measurements, and AI predictions with explicit provenance.
        </p>
      </div>

      {data && data.missing_or_non_comparable_notes.length > 0 && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-xs text-amber-200 space-y-1">
          <div className="font-semibold">Missing / Non-Comparable Modalities</div>
          {data.missing_or_non_comparable_notes.map((note) => (
            <div key={note}>• {note}</div>
          ))}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="aero-panel p-5">
          <h2 className="mb-3 text-sm font-semibold">Drag Force vs Speed (Theoretical Vehicle Curves)</h2>
          {!data || data.vehicle_series.length === 0 ? (
            <div className="text-xs text-slate-400">Register vehicles to view speed-drag curves.</div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.speed_curves}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="speed_kmh" stroke="#94a3b8" unit=" km/h" />
                  <YAxis stroke="#94a3b8" unit=" N" />
                  <Tooltip contentStyle={{ backgroundColor: '#0b1120', borderColor: '#1e293b' }} />
                  <Legend />
                  {data.vehicle_series.map((name, idx) => (
                    <Line
                      key={name}
                      type="monotone"
                      dataKey={name}
                      stroke={COLORS[idx % COLORS.length]}
                      strokeWidth={2}
                      dot={false}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="aero-panel p-5">
          <h2 className="mb-3 text-sm font-semibold">Crosswind Yaw Effect (Effective Cd vs Yaw)</h2>
          {!data || data.yaw_curves.length === 0 ? (
            <div className="text-xs text-slate-400">No primary vehicle available.</div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.yaw_curves}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="wind_yaw_proxy_deg" stroke="#94a3b8" unit="°" />
                  <YAxis stroke="#94a3b8" />
                  <Tooltip contentStyle={{ backgroundColor: '#0b1120', borderColor: '#1e293b' }} />
                  <Line type="monotone" dataKey="effective_cd" name="Effective Cd" stroke="#22d3ee" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      <div className="aero-panel p-5">
        <h2 className="mb-3 text-sm font-semibold">CFD vs Experimental vs AI Drag Comparison</h2>
        {!data || data.three_way_records.length === 0 ? (
          <div className="text-xs text-slate-400">
            No CFD, experimental, or AI prediction records exist yet.
          </div>
        ) : (
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.three_way_records}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="label" stroke="#94a3b8" />
                <YAxis stroke="#94a3b8" unit=" N" />
                <Tooltip contentStyle={{ backgroundColor: '#0b1120', borderColor: '#1e293b' }} />
                <Bar dataKey="drag_force_n" name="Drag Force (N)" fill="#06b6d4" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>
    </div>
  );
}
