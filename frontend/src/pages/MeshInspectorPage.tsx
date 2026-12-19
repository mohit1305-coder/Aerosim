import { useState } from 'react';

const PRESETS = {
  coarse: { cell: 0.4, layers: 3, wake: 2, surface: 3, estCells: '350k – 800k' },
  medium: { cell: 0.25, layers: 5, wake: 3, surface: 4, estCells: '1.5M – 3.5M' },
  fine: { cell: 0.14, layers: 8, wake: 4, surface: 5, estCells: '6M – 14M' },
};

export function MeshInspectorPage() {
  const [frontalArea, setFrontalArea] = useState(2.25);
  const [domainWidth, setDomainWidth] = useState(16);
  const [domainHeight, setDomainHeight] = useState(10);
  const [preset, setPreset] = useState<'coarse' | 'medium' | 'fine'>('medium');

  const blockagePct = (frontalArea / Math.max(0.1, domainWidth * domainHeight)) * 100;
  const info = PRESETS[preset];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
          Mesh & Domain Inspector
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Verify virtual wind-tunnel blockage ratio and snappyHexMesh / Gmsh refinement thresholds prior to launching OpenFOAM.
        </p>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <div className="aero-panel space-y-4 p-5">
          <h2 className="text-base font-semibold">Blockage Ratio Calculator</h2>
          <div>
            <label className="text-xs text-slate-400">Vehicle Frontal Area (m²)</label>
            <input
              type="number"
              step="0.01"
              value={frontalArea}
              onChange={(e) => setFrontalArea(Number(e.target.value))}
              className="aero-input"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs text-slate-400">Domain Width (m)</label>
              <input
                type="number"
                value={domainWidth}
                onChange={(e) => setDomainWidth(Number(e.target.value))}
                className="aero-input"
              />
            </div>
            <div>
              <label className="text-xs text-slate-400">Domain Height (m)</label>
              <input
                type="number"
                value={domainHeight}
                onChange={(e) => setDomainHeight(Number(e.target.value))}
                className="aero-input"
              />
            </div>
          </div>
          <div
            className={`rounded-lg border p-3 text-sm font-mono ${
              blockagePct > 10
                ? 'border-red-500/40 bg-red-500/10 text-red-300'
                : blockagePct > 3
                  ? 'border-amber-500/40 bg-amber-500/10 text-amber-300'
                  : 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
            }`}
          >
            Blockage Ratio: {blockagePct.toFixed(2)}%{' '}
            {blockagePct <= 3 ? '(Optimal <= 3%)' : blockagePct <= 10 ? '(Warning > 3%)' : '(Invalid > 10%)'}
          </div>
        </div>

        <div className="aero-panel space-y-4 p-5">
          <h2 className="text-base font-semibold">Mesh Preset & Quality Targets</h2>
          <div className="flex gap-2">
            {(['coarse', 'medium', 'fine'] as const).map((p) => (
              <button
                key={p}
                type="button"
                onClick={() => setPreset(p)}
                className={preset === p ? 'aero-btn-primary capitalize' : 'aero-btn-secondary capitalize'}
              >
                {p}
              </button>
            ))}
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-lg border border-slate-800 p-3">
              <div className="text-slate-400">Base Cell Size</div>
              <div className="mt-1 font-mono text-base">{info.cell} m</div>
            </div>
            <div className="rounded-lg border border-slate-800 p-3">
              <div className="text-slate-400">Boundary Layers</div>
              <div className="mt-1 font-mono text-base">{info.layers} prism layers</div>
            </div>
            <div className="rounded-lg border border-slate-800 p-3">
              <div className="text-slate-400">Wake / Surface Level</div>
              <div className="mt-1 font-mono text-base">
                L{info.wake} / L{info.surface}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 p-3">
              <div className="text-slate-400">Typical Cell Count</div>
              <div className="mt-1 font-mono text-base">{info.estCells}</div>
            </div>
          </div>
          <div className="text-xs text-slate-400">
            Enforced checkMesh limits: Max Non-Orthogonality &lt; 70°, Max Internal Skewness &lt; 4.0.
          </div>
        </div>
      </div>
    </div>
  );
}
