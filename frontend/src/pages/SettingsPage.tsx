import { FormEvent, useEffect, useState } from 'react';
import { apiClient } from '../services/api';
import { useAuthStore } from '../store/authStore';
import { useUIStore } from '../store/uiStore';
import type { SessionRecord } from '../types';

export function SettingsPage() {
  const { user, initialize } = useAuthStore();
  const { pushToast } = useUIStore();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [sessions, setSessions] = useState<SessionRecord[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    apiClient
      .get<SessionRecord[]>('/auth/sessions')
      .then((res) => setSessions(res.data))
      .catch(() => {});
  }, []);

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await apiClient.put('/auth/me', { full_name: fullName });
      await initialize();
      pushToast({ type: 'success', title: 'Profile updated' });
    } catch {
      pushToast({ type: 'error', title: 'Failed to update profile' });
    } finally {
      setSaving(false);
    }
  }

  async function revokeSession(id: string) {
    try {
      await apiClient.delete(`/auth/sessions/${id}`);
      setSessions((prev) =>
        prev.map((s) =>
          s.id === id ? { ...s, revoked_at: new Date().toISOString() } : s,
        ),
      );
      pushToast({ type: 'info', title: 'Session revoked' });
    } catch {
      pushToast({ type: 'error', title: 'Could not revoke session' });
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
        Account & Security Settings
      </h1>

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handleSave} className="aero-panel space-y-4 p-6">
          <h2 className="text-base font-semibold">User Profile</h2>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Email</label>
            <input type="text" disabled value={user?.email || ''} className="aero-input opacity-60" />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="aero-input"
            />
          </div>
          <button type="submit" disabled={saving} className="aero-btn-primary">
            {saving ? 'Saving...' : 'Save Profile'}
          </button>
        </form>

        <div className="aero-panel p-6">
          <h2 className="text-base font-semibold">Active Refresh Sessions</h2>
          <div className="mt-4 space-y-2">
            {sessions.length === 0 ? (
              <div className="text-xs text-slate-400">No recorded sessions.</div>
            ) : (
              sessions.map((s) => (
                <div
                  key={s.id}
                  className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                >
                  <div>
                    <div className="font-mono text-slate-200">
                      {s.ip_address || 'unknown IP'}
                    </div>
                    <div className="text-slate-400">
                      Created {new Date(s.created_at).toLocaleString()}
                    </div>
                  </div>
                  {s.revoked_at ? (
                    <span className="text-slate-500">Revoked</span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => void revokeSession(s.id)}
                      className="text-red-400 hover:underline"
                    >
                      Revoke
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
