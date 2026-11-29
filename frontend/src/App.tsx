import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import { NAV_ITEMS } from "./nav";
import AboutPage from "./pages/AboutPage";
import AdminPage from "./pages/AdminPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import AuditPage from "./pages/AuditPage";
import ChangeRecordsPage from "./pages/ChangeRecordsPage";
import FairnessPage from "./pages/FairnessPage";
import FollowUpsPage from "./pages/FollowUpsPage";
import HomePage from "./pages/HomePage";
import IncidentsPage from "./pages/IncidentsPage";
import LoginPage from "./pages/LoginPage";
import MonitoringPage from "./pages/MonitoringPage";
import PatientPage from "./pages/PatientPage";
import RegistryPage from "./pages/RegistryPage";
import ReportsPage from "./pages/ReportsPage";
import RolloutPage from "./pages/RolloutPage";
import SettingsHistoryPage from "./pages/SettingsHistoryPage";
import SimulationPage from "./pages/SimulationPage";
import TrainingPage from "./pages/TrainingPage";
import WhatIfPage from "./pages/WhatIfPage";
import WorklistPage from "./pages/WorklistPage";

const PAGES: Record<string, JSX.Element> = {
  "/": <HomePage />,
  "/worklist": <WorklistPage />,
  "/follow-ups": <FollowUpsPage />,
  "/training": <TrainingPage />,
  "/monitoring": <MonitoringPage />,
  "/fairness": <FairnessPage />,
  "/incidents": <IncidentsPage />,
  "/audit": <AuditPage />,
  "/registry": <RegistryPage />,
  "/change-records": <ChangeRecordsPage />,
  "/what-if": <WhatIfPage />,
  "/rollout": <RolloutPage />,
  "/analytics": <AnalyticsPage />,
  "/reports": <ReportsPage />,
  "/simulation": <SimulationPage />,
  "/admin": <AdminPage />,
  "/settings-history": <SettingsHistoryPage />,
  "/about": <AboutPage />,
};

function Guard({ anyOf, children }: { anyOf: string[]; children: JSX.Element }) {
  const { can } = useAuth();
  if (anyOf.length && !can(...anyOf)) {
    return <div className="card p-8 text-sm text-slate-600">Your role does not have access to this page. Sign out and pick another demo account to see it.</div>;
  }
  return children;
}

export default function App() {
  const { me, loading } = useAuth();
  if (loading) {
    return <div className="flex h-screen items-center justify-center bg-forest text-sm text-[#a9c2b6]">Loading</div>;
  }
  if (!me) {
    return (
      <Routes>
        <Route path="*" element={<LoginPage />} />
      </Routes>
    );
  }
  return (
    <Layout>
      <Routes>
        {NAV_ITEMS.map((item) => (
          <Route key={item.path} path={item.path} element={<Guard anyOf={item.anyOf}>{PAGES[item.path]}</Guard>} />
        ))}
        <Route path="/patients/:id" element={<Guard anyOf={["worklist.view"]}><PatientPage /></Guard>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}
