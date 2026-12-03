import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import { NAV_ITEMS } from "./nav";
import AboutPage from "./pages/AboutPage";
import AdminPage from "./pages/AdminPage";
import AuditPage from "./pages/AuditPage";
import FairnessPage from "./pages/FairnessPage";
import FollowUpsPage from "./pages/FollowUpsPage";
import HomePage from "./pages/HomePage";
import IncidentsPage from "./pages/IncidentsPage";
import LoginPage from "./pages/LoginPage";
import MonitoringPage from "./pages/MonitoringPage";
import PatientPage from "./pages/PatientPage";
import ReportsPage from "./pages/ReportsPage";
import SettingsHistoryPage from "./pages/SettingsHistoryPage";
import WorklistPage from "./pages/WorklistPage";
import ManualDischargePage from "./pages/ManualDischargePage";

const PAGES: Record<string, JSX.Element> = {
  "/": <HomePage />,
  "/worklist": <WorklistPage />,
  "/follow-ups": <FollowUpsPage />,
  "/monitoring": <MonitoringPage />,
  "/fairness": <FairnessPage />,
  "/incidents": <IncidentsPage />,
  "/audit": <AuditPage />,
  "/reports": <ReportsPage />,
  "/admin": <AdminPage />,
  "/settings-history": <SettingsHistoryPage />,
  "/about": <AboutPage />,
};

function Guard({ anyOf, children }: { anyOf: string[]; children: JSX.Element }) {
  const { can } = useAuth();
  if (anyOf.length && !can(...anyOf)) {
    return <div className="card p-8 text-sm text-slate-600">Your account does not have access to this page.</div>;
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
        <Route path="/simulation" element={<Navigate to="/admin?tab=data" replace />} />
        <Route path="/worklist/new" element={<Guard anyOf={["review.record"]}><ManualDischargePage /></Guard>} />
        <Route path="/patients/:id" element={<Guard anyOf={["worklist.view"]}><PatientPage /></Guard>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}
