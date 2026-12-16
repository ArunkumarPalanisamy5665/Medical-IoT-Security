import { useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAuthStore } from "@/stores/authStore";
import { AppShell } from "@/components/layout/AppShell";
import { LandingPage } from "@/pages/LandingPage";
import { PricingPage } from "@/pages/PricingPage";
import { LoginPage } from "@/pages/LoginPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { AcademicDemoPage } from "@/pages/AcademicDemoPage";
import { VirtualHospitalPage } from "@/pages/VirtualHospitalPage";
import { AlertsIncidentsPage } from "@/pages/AlertsIncidentsPage";
import { ReplayPage } from "@/pages/ReplayPage";
import { PredictionPage } from "@/pages/PredictionPage";
import { ModelsPage } from "@/pages/ModelsPage";
import { ExplainableAIPage } from "@/pages/ExplainableAIPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { DatasetsPage } from "@/pages/DatasetsPage";
import { PreprocessingPage } from "@/pages/PreprocessingPage";
import { UsersAuditPage } from "@/pages/UsersAuditPage";
import { SettingsPage } from "@/pages/SettingsPage";
import { Skeleton } from "@/components/ui/Primitives";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, refetchOnWindowFocus: false },
  },
});

function ProtectedRoute({
  permission,
  children,
}: {
  permission?: string;
  children: React.ReactNode;
}) {
  const { user, initialized, hasPermission } = useAuthStore();
  if (!initialized) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--bg-canvas)] p-6">
        <Skeleton className="h-24 w-64" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  if (permission && !hasPermission(permission)) {
    return <Navigate to="/app/overview" replace />;
  }
  return <>{children}</>;
}

function AppRoutes() {
  const fetchAuthStatus = useAuthStore((s) => s.fetchAuthStatus);

  useEffect(() => {
    fetchAuthStatus();
  }, [fetchAuthStatus]);

  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/pricing" element={<PricingPage />} />
      <Route path="/login" element={<LoginPage />} />

      <Route
        path="/app"
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/app/overview" replace />} />
        <Route path="academic" element={<AcademicDemoPage />} />
        <Route path="hospital" element={<VirtualHospitalPage />} />
        <Route path="incidents" element={<AlertsIncidentsPage />} />
        <Route path="overview" element={<OverviewPage />} />
        <Route path="replay" element={<ReplayPage />} />
        <Route path="predict" element={<PredictionPage />} />
        <Route path="models" element={<ModelsPage />} />
        <Route path="xai" element={<ExplainableAIPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route
          path="datasets"
          element={
            <ProtectedRoute permission="manage_datasets">
              <DatasetsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="preprocessing"
          element={
            <ProtectedRoute permission="run_preprocessing">
              <PreprocessingPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="users"
          element={
            <ProtectedRoute permission="manage_users">
              <UsersAuditPage />
            </ProtectedRoute>
          }
        />
        <Route path="settings" element={<SettingsPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
