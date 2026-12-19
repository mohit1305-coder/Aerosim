import { LogOut, Moon, Sun, X } from 'lucide-react';
import { ReactNode } from 'react';
import { useAuthStore } from '../../store/authStore';
import { useUIStore } from '../../store/uiStore';
import { Sidebar } from './Sidebar';

export function AppShell({ children }: { children: ReactNode }) {
  const { user, activeOrganizationId, setActiveOrganization, logout } =
    useAuthStore();
  const { theme, toggleTheme, toasts, dismissToast } = useUIStore();

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 dark:bg-navy-950">
      <Sidebar />
      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-14 items-center justify-between border-b border-slate-200 bg-white/90 px-6 backdrop-blur dark:border-slate-800 dark:bg-navy-900/90">
          <div className="flex items-center gap-3">
            {user && user.organizations.length > 0 && (
              <select
                aria-label="Active organization"
                value={activeOrganizationId || user.organizations[0].id}
                onChange={(e) => setActiveOrganization(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-navy-950 dark:text-slate-200"
              >
                {user.organizations.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.name} ({org.role})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="rounded-lg border border-slate-200 p-2 text-slate-600 transition hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-navy-800"
            >
              {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}
            </button>

            {user && (
              <div className="flex items-center gap-3 border-l border-slate-200 pl-3 dark:border-slate-800">
                <div className="text-right">
                  <div className="text-xs font-semibold text-slate-900 dark:text-slate-100">
                    {user.full_name}
                  </div>
                  <div className="text-[11px] font-mono text-cyan-600 dark:text-cyan-400">
                    {user.role}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void logout()}
                  title="Sign out"
                  className="rounded-lg p-2 text-slate-500 transition hover:bg-red-500/10 hover:text-red-500 dark:text-slate-400"
                >
                  <LogOut size={16} />
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>

      {toasts.length > 0 && (
        <div className="fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2">
          {toasts.map((toast) => (
            <div
              key={toast.id}
              className={`flex items-start justify-between rounded-lg border p-3 shadow-lg ${
                toast.type === 'error'
                  ? 'border-red-500/40 bg-red-950/95 text-red-100'
                  : toast.type === 'success'
                    ? 'border-emerald-500/40 bg-emerald-950/95 text-emerald-100'
                    : toast.type === 'warning'
                      ? 'border-amber-500/40 bg-amber-950/95 text-amber-100'
                      : 'border-cyan-500/40 bg-navy-900/95 text-slate-100'
              }`}
            >
              <div>
                <div className="text-xs font-semibold">{toast.title}</div>
                {toast.message && (
                  <div className="mt-0.5 text-xs opacity-85">{toast.message}</div>
                )}
              </div>
              <button
                type="button"
                onClick={() => dismissToast(toast.id)}
                className="ml-2 opacity-70 hover:opacity-100"
              >
                <X size={14} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
