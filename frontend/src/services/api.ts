import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import type { TokenPairResponse } from '../types';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

const TOKEN_STORAGE_KEY = 'aerosim_auth_tokens';

export interface StoredTokens {
  accessToken: string;
  refreshToken: string;
  organizationId?: string | null;
}

export function getStoredTokens(): StoredTokens | null {
  try {
    const raw = localStorage.getItem(TOKEN_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as StoredTokens) : null;
  } catch {
    return null;
  }
}

export function setStoredTokens(tokens: StoredTokens | null): void {
  if (!tokens) {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    return;
  }
  localStorage.setItem(TOKEN_STORAGE_KEY, JSON.stringify(tokens));
}

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const tokens = getStoredTokens();
  if (tokens?.accessToken) {
    config.headers.Authorization = `Bearer ${tokens.accessToken}`;
  }
  if (tokens?.organizationId) {
    config.headers['X-Organization-Id'] = tokens.organizationId;
  }
  return config;
});

let refreshPromise: Promise<string | null> | null = null;

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as
      | (InternalAxiosRequestConfig & { _retry?: boolean })
      | undefined;

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !originalRequest.url?.includes('/auth/login') &&
      !originalRequest.url?.includes('/auth/refresh')
    ) {
      originalRequest._retry = true;
      const tokens = getStoredTokens();
      if (!tokens?.refreshToken) {
        setStoredTokens(null);
        return Promise.reject(error);
      }

      if (!refreshPromise) {
        refreshPromise = axios
          .post<TokenPairResponse>(`${API_BASE_URL}/auth/refresh`, {
            refresh_token: tokens.refreshToken,
          })
          .then((res) => {
            setStoredTokens({
              accessToken: res.data.access_token,
              refreshToken: res.data.refresh_token,
              organizationId:
                tokens.organizationId || res.data.user.active_organization_id,
            });
            return res.data.access_token;
          })
          .catch(() => {
            setStoredTokens(null);
            return null;
          })
          .finally(() => {
            refreshPromise = null;
          });
      }

      const newAccessToken = await refreshPromise;
      if (newAccessToken) {
        originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
        return apiClient(originalRequest);
      }
    }
    return Promise.reject(error);
  },
);
