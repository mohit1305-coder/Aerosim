import { FormEvent, useEffect, useState } from 'react';
import { Brain, Send, Sparkles } from 'lucide-react';
import { apiClient } from '../services/api';
import { useUIStore } from '../store/uiStore';
import type { Vehicle } from '../types';

interface PredictionResp {
  predicted_cd: number;
  predicted_drag_force_n: number;
  predicted_power_w: number;
  uncertainty_cd: number;
  is_out_of_distribution: boolean;
  applicability_warnings: string[];
  dataset_source_type: string;
  is_validated_physical: boolean;
}

interface OptimizeResp {
  optimizer_method: string;
  best_parameters: Record<string, string | number>;
  predicted_cd_before: number;
  predicted_cd_after: number;
  estimated_cl_after: number;
  validation_status: string;
  trials_run: number;
}

export function AILabPage() {
  const { pushToast } = useUIStore();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [vehicleId, setVehicleId] = useState('');
  const [speedMps, setSpeedMps] = useState(30);
  const [spoilerDeg, setSpoilerDeg] = useState(4);
  const [diffuserDeg, setDiffuserDeg] = useState(6);
  const [prediction, setPrediction] = useState<PredictionResp | null>(null);
  const [optimization, setOptimization] = useState<OptimizeResp | null>(null);
  const [question, setQuestion] = useState('');
  const [assistantReply, setAssistantReply] = useState<{
    answer: string;
    evidence_citations: string[];
  } | null>(null);

  useEffect(() => {
    apiClient
      .get<{ items: Vehicle[] }>('/vehicles')
      .then((res) => {
        setVehicles(res.data.items);
        if (res.data.items.length > 0) setVehicleId(res.data.items[0].id);
      })
      .catch(() => {});
  }, []);

  async function handlePredict(e: FormEvent) {
    e.preventDefault();
    try {
      const res = await apiClient.post<PredictionResp>('/ai/predict', {
        vehicle_id: vehicleId || undefined,
        vehicle_speed_mps: Number(speedMps),
        spoiler_angle_deg: Number(spoilerDeg),
        diffuser_angle_deg: Number(diffuserDeg),
      });
      setPrediction(res.data);
    } catch {
      pushToast({ type: 'error', title: 'AI prediction failed' });
    }
  }

  async function handleOptimize() {
    if (!vehicleId) return;
    try {
      const res = await apiClient.post<OptimizeResp>('/ai/optimize', {
        vehicle_id: vehicleId,
        max_cl_limit: 0.05,
        n_trials: 30,
      });
      setOptimization(res.data);
      pushToast({ type: 'info', title: 'Candidate configurations found', message: 'CFD validation required before adoption.' });
    } catch {
      pushToast({ type: 'error', title: 'Optimization failed' });
    }
  }

  async function handleAsk(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    try {
      const res = await apiClient.post<{ answer: string; evidence_citations: string[] }>(
        '/ai/assistant',
        { question },
      );
      setAssistantReply(res.data);
    } catch {
      pushToast({ type: 'error', title: 'Assistant query failed' });
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          AI Aerodynamics Lab
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          ML drag prediction with applicability warnings, constrained configuration optimization, and database-grounded engineering assistant.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handlePredict} className="aero-panel space-y-4 p-5">
          <div className="flex items-center gap-2 font-semibold">
            <Brain size={18} className="text-cyan-400" /> AI Drag & Uncertainty Predictor
          </div>
          <select
            value={vehicleId}
            onChange={(e) => setVehicleId(e.target.value)}
            className="aero-input"
          >
            <option value="">Default vehicle dimensions</option>
            {vehicles.map((v) => (
              <option key={v.id} value={v.id}>
                {v.year} {v.manufacturer} {v.model}
              </option>
            ))}
          </select>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label className="text-[11px] text-slate-400">Speed (m/s)</label>
              <input
                type="number"
                value={speedMps}
                onChange={(e) => setSpeedMps(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Spoiler (°)</label>
              <input
                type="number"
                value={spoilerDeg}
                onChange={(e) => setSpoilerDeg(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="text-[11px] text-slate-400">Diffuser (°)</label>
              <input
                type="number"
                value={diffuserDeg}
                onChange={(e) => setDiffuserDeg(Number(e.target.value))}
                className="aero-input"
              />
            </div>
          </div>

          <div className="flex gap-2">
            <button type="submit" className="aero-btn-primary">
              Run AI Prediction
            </button>
            <button
              type="button"
              disabled={!vehicleId}
              onClick={() => void handleOptimize()}
              className="aero-btn-secondary"
            >
              <Sparkles size={15} /> Optimize Design
            </button>
          </div>

          {prediction && (
            <div className="rounded-xl border border-slate-800 p-4 space-y-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono text-cyan-400">
                  Cd = {prediction.predicted_cd.toFixed(4)} ± {prediction.uncertainty_cd.toFixed(4)}
                </span>
                <span className="rounded bg-amber-500/20 px-2 py-0.5 font-mono text-amber-300">
                  {prediction.dataset_source_type} •{' '}
                  {prediction.is_validated_physical ? 'VALIDATED' : 'UNVALIDATED'}
                </span>
              </div>
              <div className="text-slate-300">
                Predicted Drag Force: {prediction.predicted_drag_force_n.toFixed(1)} N • Power:{' '}
                {(prediction.predicted_power_w / 1000).toFixed(2)} kW
              </div>
              {prediction.applicability_warnings.map((w) => (
                <div key={w} className="text-amber-300">
                  ⚠ {w}
                </div>
              ))}
            </div>
          )}

          {optimization && (
            <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/5 p-4 space-y-2 text-xs">
              <div className="flex justify-between font-semibold">
                <span>Optimization Candidate ({optimization.optimizer_method})</span>
                <span className="font-mono text-emerald-400">
                  Cd: {optimization.predicted_cd_before} → {optimization.predicted_cd_after}
                </span>
              </div>
              <div className="font-mono text-amber-300">{optimization.validation_status}</div>
              <pre className="overflow-x-auto rounded bg-navy-950 p-2 text-[11px] text-slate-300">
                {JSON.stringify(optimization.best_parameters, null, 2)}
              </pre>
            </div>
          )}
        </form>

        <div className="aero-panel flex flex-col justify-between p-5 space-y-4">
          <div className="space-y-3">
            <h2 className="text-base font-semibold">Data-Grounded Engineering Assistant</h2>
            <p className="text-xs text-slate-400">
              Ask about your vehicles, CFD convergence, crosswind sensitivity, or experimental comparisons. Answers are strictly derived from stored organization records.
            </p>
            <div className="flex flex-wrap gap-1.5">
              {[
                'Why did drag increase at 120 km/h?',
                'Which design has the lowest reference Cd?',
                'Compare CFD and wind tunnel results',
              ].map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => setQuestion(q)}
                  className="aero-btn-secondary py-1 px-2 text-[11px]"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>

          {assistantReply && (
            <div className="rounded-xl border border-slate-800 bg-navy-950 p-4 text-xs space-y-2">
              <p className="leading-relaxed text-slate-200">{assistantReply.answer}</p>
              {assistantReply.evidence_citations.length > 0 && (
                <div className="text-[11px] font-mono text-cyan-400">
                  Sources: {assistantReply.evidence_citations.join(' | ')}
                </div>
              )}
            </div>
          )}

          <form onSubmit={handleAsk} className="flex gap-2">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask an engineering question..."
              className="aero-input flex-1"
            />
            <button type="submit" className="aero-btn-primary">
              <Send size={15} /> Ask
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
