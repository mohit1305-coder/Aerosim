import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { ProtectedRoute } from './components/layout/ProtectedRoute';
import { AdminPage } from './pages/AdminPage';
import { AILabPage } from './pages/AILabPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { CFDWorkspacePage } from './pages/CFDWorkspacePage';
import { ComparisonStudioPage } from './pages/ComparisonStudioPage';
import { DashboardPage } from './pages/DashboardPage';
import { DragCalculatorPage } from './pages/DragCalculatorPage';
import { ExperimentManagerPage } from './pages/ExperimentManagerPage';
import { LiveTestingPage } from './pages/LiveTestingPage';
import { LoginPage } from './pages/LoginPage';
import { MeshInspectorPage } from './pages/MeshInspectorPage';
import { RegisterPage } from './pages/RegisterPage';
import { ReportsPage } from './pages/ReportsPage';
import { SettingsPage } from './pages/SettingsPage';
import { Vehicle3DStudioPage } from './pages/Vehicle3DStudioPage';
import { VehicleLibraryPage } from './pages/VehicleLibraryPage';
import { WindSimulatorPage } from './pages/WindSimulatorPage';
import { useAuthStore } from './store/authStore';

export function App() {
  const initialize = useAuthStore((s) => s.initialize);

  useEffect(() => {
    void initialize();
  }, [initialize]);

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/*"
          element={
            <ProtectedRoute>
              <AppShell>
                <Routes>
                  <Route path="/" element={<DashboardPage />} />
                  <Route path="/vehicles" element={<VehicleLibraryPage />} />
                  <Route path="/studio-3d" element={<Vehicle3DStudioPage />} />
                  <Route path="/experiments" element={<ExperimentManagerPage />} />
                  <Route path="/calculator" element={<DragCalculatorPage />} />
                  <Route path="/wind" element={<WindSimulatorPage />} />
                  <Route path="/cfd" element={<CFDWorkspacePage />} />
                  <Route path="/mesh" element={<MeshInspectorPage />} />
                  <Route path="/live-testing" element={<LiveTestingPage />} />
                  <Route path="/ai-lab" element={<AILabPage />} />
                  <Route path="/compare" element={<ComparisonStudioPage />} />
                  <Route path="/analytics" element={<AnalyticsPage />} />
                  <Route path="/reports" element={<ReportsPage />} />
                  <Route path="/settings" element={<SettingsPage />} />
                  <Route path="/admin" element={<AdminPage />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </AppShell>
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
