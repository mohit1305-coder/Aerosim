import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiClient } from '../services/api';

interface OverviewResponse {
  is_empty: boolean;
  counts: {
    total_vehicles: number;
    total_experiments: number;
    completed_simulations: number;
    running_simulations: number;
    failed_simulations: number;
    active_sensors: number;
    total_test_sessions: number;
    ml_models: number;
  };
}

export function AnalyticsPage() {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiClient
      .get<OverviewResponse>('/analytics/overview')
      .then((res) => setData(res.data))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="aero-panel p-6 text-sm text-slate-400">Loading database KPIs...</div>;
  }

  if (!data || data.is_empty) {
    return (
      <div className="aero-panel p-8 space-y-3">
        <h1 className="text-xl font-semibold">Engineering Analytics</h1>
        <p className="text-sm text-slate-400">
          Your organization database currently has 0 vehicles, experiments, and telemetry sessions. AeroSim never fabricates statistics — register a vehicle or run a test to populate real metrics.
        </p>
        <div className="pt-2">
          <Link to="/vehicles" className="aero-btn-primary">
            Register First Vehicle
          </Link>
        </div>
      </div>
    );
  }

  const cards = [
    { label: 'Total Vehicles', value: data.counts.total_vehicles },
    { label: 'Total Experiments', value: data.counts.total_experiments },
    { label: 'Completed CFD Sims', value: data.counts.completed_simulations },
    { label: 'Running CFD Sims', value: data.counts.running_simulations },
    { label: 'Failed CFD Sims', value: data.counts.failed_simulations },
    { label: 'Active Sensors', value: data.counts.active_sensors },
    { label: 'Test Sessions', value: data.counts.total_test_sessions },
    { label: 'ML Models', value: data.counts.ml_models },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          Engineering Analytics
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Live counts aggregated directly from PostgreSQL organization records.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="aero-panel p-5">
            <div className="text-xs font-mono uppercase text-slate-400">{c.label}</div>
            <div className="mt-2 text-3xl font-semibold font-mono text-cyan-400">
              {c.value}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
