import { FormEvent, useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { apiClient } from '../services/api';
import { useUIStore } from '../store/uiStore';

interface ReportItem {
  id: string;
  title: string;
  report_format: string;
  file_size_bytes: number;
  created_at: string;
}

interface ExperimentItem {
  id: string;
  title: string;
}

export function ReportsPage() {
  const { pushToast } = useUIStore();
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [experiments, setExperiments] = useState<ExperimentItem[]>([]);
  const [experimentId, setExperimentId] = useState('');
  const [format, setFormat] = useState<'pdf' | 'csv'>('pdf');
  const [conclusions, setConclusions] = useState('');

  async function load() {
    try {
      const [repRes, expRes] = await Promise.all([
        apiClient.get<ReportItem[]>('/reports'),
        apiClient.get<ExperimentItem[]>('/experiments'),
      ]);
      setReports(repRes.data);
      setExperiments(expRes.data);
      if (!experimentId && expRes.data.length > 0) {
        setExperimentId(expRes.data[0].id);
      }
    } catch {
      // Handled gracefully
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function handleGenerate(e: FormEvent) {
    e.preventDefault();
    if (!experimentId) return;
    try {
      await apiClient.post('/reports', {
        experiment_id: experimentId,
        report_format: format,
        conclusions: conclusions || undefined,
      });
      pushToast({ type: 'success', title: 'Engineering report generated' });
      await load();
    } catch {
      pushToast({ type: 'error', title: 'Report generation failed' });
    }
  }

  async function handleDownload(rep: ReportItem) {
    const res = await apiClient.get<Blob>(`/reports/${rep.id}/download`, {
      responseType: 'blob',
    });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement('a');
    a.href = url;
    a.download = `aerosim_report_${rep.id}.${rep.report_format}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          Engineering Reports
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Generate ReportLab PDF and CSV engineering reports with strict theoretical/CFD/experimental/AI labeling.
        </p>
      </div>

      <form onSubmit={handleGenerate} className="aero-panel grid gap-3 p-5 md:grid-cols-4 items-end">
        <div>
          <label className="mb-1 block text-xs text-slate-400">Experiment</label>
          <select
            required
            value={experimentId}
            onChange={(e) => setExperimentId(e.target.value)}
            className="aero-input"
          >
            <option value="">Select experiment</option>
            {experiments.map((e) => (
              <option key={e.id} value={e.id}>
                {e.title}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs text-slate-400">Format</label>
          <select
            value={format}
            onChange={(e) => setFormat(e.target.value as 'pdf' | 'csv')}
            className="aero-input"
          >
            <option value="pdf">PDF (ReportLab)</option>
            <option value="csv">CSV Data Export</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block text-xs text-slate-400">Engineering Conclusions</label>
          <input
            value={conclusions}
            onChange={(e) => setConclusions(e.target.value)}
            placeholder="Optional summary notes..."
            className="aero-input"
          />
        </div>
        <button type="submit" disabled={!experimentId} className="aero-btn-primary">
          Generate Report
        </button>
      </form>

      <div className="aero-panel p-5">
        <h2 className="mb-3 text-base font-semibold">Generated Reports</h2>
        {reports.length === 0 ? (
          <div className="text-xs text-slate-400">No reports generated yet.</div>
        ) : (
          <div className="space-y-2">
            {reports.map((rep) => (
              <div
                key={rep.id}
                className="flex items-center justify-between rounded-lg border border-slate-800 px-4 py-3 text-xs"
              >
                <div>
                  <div className="font-medium text-slate-100">{rep.title}</div>
                  <div className="font-mono text-slate-400">
                    {rep.report_format.toUpperCase()} • {(rep.file_size_bytes / 1024).toFixed(1)} KB •{' '}
                    {new Date(rep.created_at).toLocaleString()}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void handleDownload(rep)}
                  className="aero-btn-secondary py-1.5 text-xs"
                >
                  <Download size={14} /> Download
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
