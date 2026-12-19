import { useEffect, useState } from 'react';
import { apiClient } from '../services/api';
import { useAuthStore } from '../store/authStore';
import { useUIStore } from '../store/uiStore';
import type { AuditLogEntry, User, UserRole } from '../types';

export function AdminPage() {
  const { user } = useAuthStore();
  const { pushToast } = useUIStore();
  const [users, setUsers] = useState<User[]>([]);
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (user?.role !== 'Administrator') return;
    Promise.all([
      apiClient.get<User[]>('/admin/users'),
      apiClient.get<AuditLogEntry[]>('/admin/audit-logs'),
    ])
      .then(([uRes, lRes]) => {
        setUsers(uRes.data);
        setLogs(lRes.data);
      })
      .catch(() => setError('Failed to load administrative records.'));
  }, [user]);

  if (user?.role !== 'Administrator') {
    return (
      <div className="aero-panel p-6 text-sm text-amber-400">
        Administrator role required to access user RBAC management and audit logs.
      </div>
    );
  }

  async function updateRole(targetId: string, role: UserRole) {
    try {
      const res = await apiClient.put<User>(`/admin/users/${targetId}/role`, { role });
      setUsers((prev) => prev.map((u) => (u.id === targetId ? res.data : u)));
      pushToast({ type: 'success', title: 'Role updated', message: `${res.data.email} → ${role}` });
    } catch {
      pushToast({ type: 'error', title: 'Failed to update role' });
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900 dark:text-white">
        Administration & Audit Trail
      </h1>
      {error && <div className="text-sm text-red-400">{error}</div>}

      <div className="aero-panel overflow-x-auto p-5">
        <h2 className="mb-3 text-base font-semibold">User Access Control</h2>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 text-slate-400">
            <tr>
              <th className="py-2">Name</th>
              <th className="py-2">Email</th>
              <th className="py-2">Role</th>
              <th className="py-2">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="py-2.5 font-medium">{u.full_name}</td>
                <td className="py-2.5 font-mono text-slate-400">{u.email}</td>
                <td className="py-2.5">
                  <select
                    value={u.role}
                    onChange={(e) => void updateRole(u.id, e.target.value as UserRole)}
                    className="rounded border border-slate-700 bg-navy-950 px-2 py-1 text-xs"
                  >
                    {['Administrator', 'Engineer', 'Researcher', 'Student', 'Viewer'].map((r) => (
                      <option key={r} value={r}>
                        {r}
                      </option>
                    ))}
                  </select>
                </td>
                <td className="py-2.5">{u.is_active ? 'Active' : 'Disabled'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="aero-panel overflow-x-auto p-5">
        <h2 className="mb-3 text-base font-semibold">Recent Security Audit Logs</h2>
        <div className="space-y-2 text-xs">
          {logs.map((log) => (
            <div key={log.id} className="flex justify-between border-b border-slate-800/50 py-1.5">
              <span className="font-mono text-cyan-400">{log.action}</span>
              <span className="text-slate-400">
                {log.resource_type} {log.resource_id || ''}
              </span>
              <span className="text-slate-500">
                {new Date(log.created_at).toLocaleString()}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
