import { create } from 'zustand';
import {
  apiClient,
  getStoredTokens,
  setStoredTokens,
} from '../services/api';
import type { TokenPairResponse, User, UserRole } from '../types';

interface AuthState {
  user: User | null;
  activeOrganizationId: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  error: string | null;
  initialize: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    organization_name?: string;
    role: UserRole;
  }) => Promise<void>;
  logout: () => Promise<void>;
  setActiveOrganization: (orgId: string) => void;
  clearError: () => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  activeOrganizationId: null,
  isAuthenticated: false,
  isLoading: true,
  error: null,

  initialize: async () => {
    const tokens = getStoredTokens();
    if (!tokens?.accessToken) {
      set({ user: null, isAuthenticated: false, isLoading: false });
      return;
    }
    try {
      const res = await apiClient.get<User>('/auth/me');
      set({
        user: res.data,
        activeOrganizationId:
          tokens.organizationId || res.data.active_organization_id || null,
        isAuthenticated: true,
        isLoading: false,
      });
    } catch {
      setStoredTokens(null);
      set({
        user: null,
        activeOrganizationId: null,
        isAuthenticated: false,
        isLoading: false,
      });
    }
  },

  login: async (email, password) => {
    set({ isLoading: true, error: null });
    try {
      const res = await apiClient.post<TokenPairResponse>('/auth/login', {
        email,
        password,
      });
      const orgId = res.data.user.active_organization_id || null;
      setStoredTokens({
        accessToken: res.data.access_token,
        refreshToken: res.data.refresh_token,
        organizationId: orgId,
      });
      set({
        user: res.data.user,
        activeOrganizationId: orgId,
        isAuthenticated: true,
        isLoading: false,
      });
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail || 'Authentication failed. Check credentials and server connection.';
      set({ error: msg, isLoading: false });
      throw new Error(msg);
    }
  },

  register: async (payload) => {
    set({ isLoading: true, error: null });
    try {
      const res = await apiClient.post<TokenPairResponse>(
        '/auth/register',
        payload,
      );
      const orgId = res.data.user.active_organization_id || null;
      setStoredTokens({
        accessToken: res.data.access_token,
        refreshToken: res.data.refresh_token,
        organizationId: orgId,
      });
      set({
        user: res.data.user,
        activeOrganizationId: orgId,
        isAuthenticated: true,
        isLoading: false,
      });
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail || 'Registration failed.';
      set({ error: msg, isLoading: false });
      throw new Error(msg);
    }
  },

  logout: async () => {
    const tokens = getStoredTokens();
    try {
      if (tokens?.accessToken) {
        await apiClient.post('/auth/logout', {
          refresh_token: tokens.refreshToken,
        });
      }
    } catch {
      // Always clear local session even if server unreachable
    } finally {
      setStoredTokens(null);
      set({
        user: null,
        activeOrganizationId: null,
        isAuthenticated: false,
      });
    }
  },

  setActiveOrganization: (orgId) => {
    const tokens = getStoredTokens();
    if (tokens) {
      setStoredTokens({ ...tokens, organizationId: orgId });
    }
    if (get().user) {
      set({ activeOrganizationId: orgId });
    }
  },

  clearError: () => set({ error: null }),
}));
