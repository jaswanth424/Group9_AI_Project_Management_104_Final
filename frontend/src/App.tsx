import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import Placeholder from "./components/Placeholder";
import { NAV_ITEMS } from "./nav";
import AboutPage from "./pages/AboutPage";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import SimulationPage from "./pages/SimulationPage";

const BUILT: Record<string, JSX.Element> = {
  "/": <HomePage />,
  "/simulation": <SimulationPage />,
  "/about": <AboutPage />,
};

function Guard({ anyOf, children }: { anyOf: string[]; children: JSX.Element }) {
  const { can } = useAuth();
  if (anyOf.length && !can(...anyOf)) {
    return (
      <div className="card p-8 text-sm text-slate-600">
        Your role does not have access to this page.
      </div>
    );
  }
  return children;
}

export default function App() {
  const { me, loading } = useAuth();
  if (loading) {
    return <div className="flex h-screen items-center justify-center text-sm text-slate-500">Loading</div>;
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
          <Route
            key={item.path}
            path={item.path}
            element={
              <Guard anyOf={item.anyOf}>{BUILT[item.path] ?? <Placeholder title={item.label} />}</Guard>
            }
          />
        ))}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}
