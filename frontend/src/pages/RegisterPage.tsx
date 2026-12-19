import { FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';
import type { UserRole } from '../types';

export function RegisterPage() {
  const navigate = useNavigate();
  const { register, error, clearError, isLoading } = useAuthStore();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [organizationName, setOrganizationName] = useState('');
  const [role, setRole] = useState<UserRole>('Engineer');
  const [password, setPassword] = useState('');

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    clearError();
    try {
      await register({
        full_name: fullName,
        email,
        organization_name: organizationName || undefined,
        role,
        password,
      });
      navigate('/');
    } catch {
      // Error surfaced via authStore
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-950 px-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-navy-900 p-8 shadow-2xl">
        <div className="mb-6">
          <h1 className="text-xl font-semibold text-white">Create AeroSim Account</h1>
          <p className="mt-1 text-xs text-slate-400">
            Provision your engineering lab organization and RBAC profile.
          </p>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Full Name
            </label>
            <input
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="aero-input"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Email
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="aero-input"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Organization / Lab Name
            </label>
            <input
              type="text"
              value={organizationName}
              onChange={(e) => setOrganizationName(e.target.value)}
              placeholder="e.g. Motorsport Aero Lab"
              className="aero-input"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Role
            </label>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as UserRole)}
              className="aero-input"
            >
              <option value="Engineer">Engineer</option>
              <option value="Researcher">Researcher</option>
              <option value="Student">Student</option>
              <option value="Viewer">Viewer</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">
              Password (min 8 chars)
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="aero-input"
            />
          </div>
          <button type="submit" disabled={isLoading} className="aero-btn-primary w-full">
            {isLoading ? 'Provisioning...' : 'Register & Launch'}
          </button>
        </form>

        <div className="mt-6 text-center text-xs text-slate-400">
          Already registered?{' '}
          <Link to="/login" className="text-cyan-400 hover:underline">
            Sign In
          </Link>
        </div>
      </div>
    </div>
  );
}
