import { create } from 'zustand';

export interface ToastNotification {
  id: string;
  type: 'info' | 'success' | 'warning' | 'error';
  title: string;
  message?: string;
}

interface UIState {
  theme: 'dark' | 'light';
  sidebarCollapsed: boolean;
  toasts: ToastNotification[];
  toggleTheme: () => void;
  toggleSidebar: () => void;
  pushToast: (toast: Omit<ToastNotification, 'id'>) => void;
  dismissToast: (id: string) => void;
}

function applyThemeClass(theme: 'dark' | 'light') {
  const root = document.documentElement;
  if (theme === 'dark') {
    root.classList.add('dark');
  } else {
    root.classList.remove('dark');
  }
}

const initialTheme =
  (localStorage.getItem('aerosim_theme') as 'dark' | 'light') || 'dark';
applyThemeClass(initialTheme);

export const useUIStore = create<UIState>((set) => ({
  theme: initialTheme,
  sidebarCollapsed: false,
  toasts: [],

  toggleTheme: () =>
    set((state) => {
      const next = state.theme === 'dark' ? 'light' : 'dark';
      localStorage.setItem('aerosim_theme', next);
      applyThemeClass(next);
      return { theme: next };
    }),

  toggleSidebar: () =>
    set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),

  pushToast: (toast) =>
    set((state) => ({
      toasts: [
        ...state.toasts.slice(-4),
        { ...toast, id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}` },
      ],
    })),

  dismissToast: (id) =>
    set((state) => ({
      toasts: state.toasts.filter((t) => t.id !== id),
    })),
}));
