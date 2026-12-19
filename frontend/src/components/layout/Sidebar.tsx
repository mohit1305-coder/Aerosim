import {
  Activity,
  BarChart3,
  Box,
  Brain,
  Calculator,
  Car,
  ChevronLeft,
  ChevronRight,
  Cpu,
  FileText,
  FlaskConical,
  GitCompare,
  Grid3x3,
  LayoutDashboard,
  Settings,
  Shield,
  Wind,
} from 'lucide-react';
import { NavLink } from 'react-router-dom';
import { useUIStore } from '../../store/uiStore';

export const SIDEBAR_ITEMS = [
  { label: 'Dashboard', path: '/', icon: LayoutDashboard },
  { label: 'Vehicle Library', path: '/vehicles', icon: Car },
  { label: 'Vehicle 3D Studio', path: '/studio-3d', icon: Box },
  { label: 'Experiment Manager', path: '/experiments', icon: FlaskConical },
  { label: 'Drag Calculator', path: '/calculator', icon: Calculator },
  { label: 'Wind Simulator', path: '/wind', icon: Wind },
  { label: 'CFD Workspace', path: '/cfd', icon: Cpu },
  { label: 'Mesh Inspector', path: '/mesh', icon: Grid3x3 },
  { label: 'Live Testing', path: '/live-testing', icon: Activity },
  { label: 'AI Lab', path: '/ai-lab', icon: Brain },
  { label: 'Comparison Studio', path: '/compare', icon: GitCompare },
  { label: 'Analytics', path: '/analytics', icon: BarChart3 },
  { label: 'Reports', path: '/reports', icon: FileText },
  { label: 'Settings', path: '/settings', icon: Settings },
  { label: 'Admin Panel', path: '/admin', icon: Shield },
] as const;

export function Sidebar() {
  const { sidebarCollapsed, toggleSidebar } = useUIStore();

  return (
    <aside
      className={`flex h-screen flex-col border-r border-slate-200 bg-white transition-all duration-200 dark:border-slate-800 dark:bg-navy-900 ${
        sidebarCollapsed ? 'w-[70px]' : 'w-64'
      }`}
    >
      <div className="flex h-14 items-center justify-between border-b border-slate-200 px-3 dark:border-slate-800">
        {!sidebarCollapsed && (
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-cyan-500 text-xs font-bold tracking-wider text-white">
              AS
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-slate-900 dark:text-white">
                AeroSim
              </div>
              <div className="text-[10px] font-mono uppercase tracking-widest text-cyan-600 dark:text-cyan-400">
                CFD & Aero Suite
              </div>
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={toggleSidebar}
          aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 dark:text-slate-400 dark:hover:bg-navy-800 dark:hover:text-slate-100"
        >
          {sidebarCollapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}
        </button>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto px-2 py-3">
        {SIDEBAR_ITEMS.map(({ label, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === '/'}
            title={sidebarCollapsed ? label : undefined}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium transition ${
                isActive
                  ? 'bg-cyan-500/15 text-cyan-600 dark:bg-cyan-500/15 dark:text-cyan-400'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-navy-800 dark:hover:text-slate-100'
              }`
            }
          >
            <Icon size={18} className="shrink-0" />
            {!sidebarCollapsed && <span className="truncate">{label}</span>}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
