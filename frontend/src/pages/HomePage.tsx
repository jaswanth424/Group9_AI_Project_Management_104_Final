import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { useStatus, ModeBadge } from "../components/Layout";
import { visibleNav } from "../nav";

const MODE_TEXT: Record<string, string> = {
  silent: "Silent pilot. Scores are being recorded but not shown to staff. They are compared with real 30-day outcomes later.",
  live: "Live. Clinicians see the risk band and the main reasons on the worklist.",
  paused: "Paused. Score display is suspended. Normal discharge care continues.",
};

export default function HomePage() {
  const { me } = useAuth();
  const { data: status } = useStatus();
  const pages = visibleNav(me?.permissions ?? []).filter((i) => i.path !== "/");
  return (
    <div className="max-w-5xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Welcome, {me?.display_name}</h1>
        <p className="text-sm text-slate-500">{me?.role_label}</p>
      </div>

      {status?.unit && (
        <div className="card p-5">
          <div className="mb-1 flex items-center gap-2">
            <span className="text-sm font-semibold">
              {status.unit.site}, {status.unit.name}
            </span>
            <ModeBadge mode={status.unit.mode} />
          </div>
          <p className="text-sm text-slate-600">{MODE_TEXT[status.unit.mode]}</p>
          {status.unit.pause_reason && <p className="mt-1 text-sm text-amber-800">Reason: {status.unit.pause_reason}</p>}
        </div>
      )}

      <div className="card p-5">
        <h2 className="mb-3 text-sm font-semibold">Your screens</h2>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {pages.map(({ path, label, icon: Icon, built }) => (
            <Link key={path} to={path}
              className="flex items-center gap-2 rounded-md border border-slate-200 px-3 py-2 text-sm hover:border-brand-500 hover:bg-brand-50">
              <Icon className="h-4 w-4 text-brand-600" aria-hidden />
              <span className="flex-1">{label}</span>
              {!built && <span className="text-[11px] text-slate-400">later phase</span>}
            </Link>
          ))}
        </div>
      </div>

      <p className="text-xs text-slate-500">{status?.advisory}</p>
    </div>
  );
}
