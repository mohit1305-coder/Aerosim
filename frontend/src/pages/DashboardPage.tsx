import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Cpu, Database, HardDrive } from 'lucide-react';
import { apiClient } from '../services/api';
import type { HealthStatus } from '../types';

export function DashboardPage() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .get<HealthStatus>('/health')
      .then((res) => setHealth(res.data))
      .catch(() => setError('Unable to reach AeroSim backend API (/api/v1/health).'))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">
            Engineering Command Center
          </h1>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Live platform diagnostics and aerodynamic workflow onboarding. No synthetic telemetry or simulated metrics are displayed until you run an experiment.
          </p>
        </div>
        <div className="flex gap-2">
          <Link to="/vehicles" className="aero-btn-secondary">
            Register Vehicle
          </Link>
          <Link to="/calculator" className="aero-btn-primary">
            Open Drag Calculator
          </Link>
        </div>
      </div>

      {loading ? (
        <div className="aero-panel p-6 text-sm text-slate-400">
          Querying backend services and CFD runtime capabilities...
        </div>
      ) : error ? (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-300">
          {error}
        </div>
      ) : (
        health && (
          <div className="grid gap-4 md:grid-cols-3">
            <div className="aero-panel p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono uppercase text-slate-400">
                  PostgreSQL Database
                </span>
                <Database size={18} className="text-cyan-400" />
              </div>
              <div className="mt-3 flex items-center gap-2 text-lg font-semibold">
                {health.database_connected ? (
                  <>
                    <CheckCircle2 size={18} className="text-emerald-400" />
                    <span>Connected</span>
                  </>
                ) : (
                  <>
                    <AlertTriangle size={18} className="text-amber-400" />
                    <span>Disconnected</span>
                  </>
                )}
              </div>
            </div>

            <div className="aero-panel p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono uppercase text-slate-400">
                  Artifact Storage
                </span>
                <HardDrive size={18} className="text-cyan-400" />
              </div>
              <div className="mt-3 text-lg font-semibold uppercase">
                {health.storage_backend}
              </div>
            </div>

            <div className="aero-panel p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono uppercase text-slate-400">
                  OpenFOAM / Gmsh Host Runtime
                </span>
                <Cpu size={18} className="text-cyan-400" />
              </div>
              <div className="mt-3 text-sm font-medium">
                {health.capabilities.openfoam_native
                  ? 'Native OpenFOAM Ready'
                  : 'Not on host PATH (Docker CFD worker configured)'}
              </div>
            </div>
          </div>
        )
      )}

      <div className="aero-panel p-6">
        <h2 className="text-base font-semibold text-slate-900 dark:text-white">
          Engineering Workflow Onboarding
        </h2>
        <div className="mt-4 grid gap-4 md:grid-cols-4">
          <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
            <div className="text-xs font-mono text-cyan-400">STEP 01</div>
            <div className="mt-1 font-medium">Vehicle & CAD</div>
            <p className="mt-1 text-xs text-slate-400">
              Register vehicle dimensions and upload STL/OBJ/GLB geometry.
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
            <div className="text-xs font-mono text-cyan-400">STEP 02</div>
            <div className="mt-1 font-medium">Analytical Physics</div>
            <p className="mt-1 text-xs text-slate-400">
              Evaluate drag, power, moist air density, and crosswind yaw vectors.
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
            <div className="text-xs font-mono text-cyan-400">STEP 03</div>
            <div className="mt-1 font-medium">OpenFOAM CFD</div>
            <p className="mt-1 text-xs text-slate-400">
              Generate domain & mesh, run simpleFoam/pimpleFoam, inspect residuals.
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
            <div className="text-xs font-mono text-cyan-400">STEP 04</div>
            <div className="mt-1 font-medium">Telemetry & AI</div>
            <p className="mt-1 text-xs text-slate-400">
              Stream MQTT sensors, compare 3-way results, and run AI optimization.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
