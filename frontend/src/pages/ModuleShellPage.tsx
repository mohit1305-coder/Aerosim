export function ModuleShellPage({
  title,
  phase,
  description,
}: {
  title: string;
  phase: string;
  description: string;
}) {
  return (
    <div className="aero-panel p-6">
      <div className="text-xs font-mono uppercase tracking-wider text-cyan-400">
        {phase}
      </div>
      <h1 className="mt-1 text-xl font-semibold text-slate-900 dark:text-white">
        {title}
      </h1>
      <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">{description}</p>
    </div>
  );
}
