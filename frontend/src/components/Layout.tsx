import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, HeartPulse, LogOut } from "lucide-react";
import type { ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { api, simClock, type Status } from "../api";
import { useAuth } from "../auth";
import { SECTIONS, visibleNav } from "../nav";
import { ConcernButton } from "./Concern";

export function useStatus() {
  return useQuery({ queryKey: ["status"], queryFn: () => api<Status>("/api/meta/status"), refetchInterval: 1500 });
}

const MODE_STYLE: Record<string, string> = {
  silent: "bg-slate-200 text-slate-700",
  live: "bg-emerald-100 text-emerald-800",
  paused: "bg-amber-100 text-amber-800",
};

export function ModeBadge({ mode }: { mode: string }) {
  return (
    <span className={`rounded px-1.5 py-0.5 text-xs font-semibold capitalize ${MODE_STYLE[mode] ?? ""}`}>{mode}</span>
  );
}

function SideNav() {
  const { me } = useAuth();
  const items = visibleNav(me?.permissions ?? []);
  return (
    <nav className="flex w-60 shrink-0 flex-col border-r border-slate-200 bg-white print:hidden">
      <div className="flex items-center gap-2 border-b border-slate-200 px-4 py-4">
        <HeartPulse className="h-6 w-6 text-brand-600" aria-hidden />
        <div className="leading-tight">
          <div className="text-sm font-semibold text-slate-900">Readmission Risk</div>
          <div className="text-xs text-slate-500">Discharge dashboard</div>
        </div>
      </div>
      <div className="flex-1 overflow-y-auto px-2 py-3">
        {SECTIONS.map((section) => {
          const inSection = items.filter((i) => i.section === section);
          if (!inSection.length) return null;
          return (
            <div key={section} className="mb-3">
              <div className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">{section}</div>
              {inSection.map(({ path, label, icon: Icon }) => (
                <NavLink
                  key={path}
                  to={path}
                  end={path === "/"}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-md px-2 py-1.5 text-sm ${
                      isActive ? "bg-brand-50 font-medium text-brand-700" : "text-slate-600 hover:bg-slate-100"
                    }`
                  }
                >
                  <Icon className="h-4 w-4" aria-hidden />
                  {label}
                </NavLink>
              ))}
            </div>
          );
        })}
      </div>
    </nav>
  );
}

function TopBar() {
  const { me, signOut } = useAuth();
  const { data: status } = useStatus();
  return (
    <header className="border-b border-slate-200 bg-white">
      <div
        role="note"
        className="flex items-center justify-center gap-2 bg-red-50 px-4 py-1 text-xs font-semibold text-red-800"
      >
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden />
        {status?.banner ?? "Simulation only. Not for clinical use."}
      </div>
      {status?.standin_warning && (
        <div className="bg-red-700 px-4 py-1 text-center text-xs font-semibold text-white">{status.standin_warning}</div>
      )}
      <div className="flex items-center gap-6 px-5 py-2 text-sm print:hidden">
        {status && (
          <>
            <Item label="Simulated time">
              <span className="font-medium tabular-nums">{simClock(status.sim)}</span>
              <span className="ml-2 text-xs text-slate-500">Week {status.sim.week}</span>
              {status.sim.playing && (
                <span className="ml-2 rounded bg-brand-50 px-1.5 py-0.5 text-xs font-medium text-brand-700">Running</span>
              )}
            </Item>
            {status.unit && (
              <Item label={status.unit.site}>
                <span className="mr-2 font-medium">{status.unit.name}</span>
                <ModeBadge mode={status.unit.mode} />
              </Item>
            )}
            <Item label="Model">
              <span className="font-mono text-xs">{status.model_version}</span>
            </Item>
            <Item label="Settings">
              <span className="font-mono text-xs">v{status.settings_version}</span>
            </Item>
          </>
        )}
        <div className="ml-auto flex items-center gap-3">
          <ConcernButton />
          <div className="text-right leading-tight">
            <div className="text-sm font-medium">{me?.display_name}</div>
            <div className="text-xs text-slate-500">
              {me?.role_label}
              {me?.site_name ? `, ${me.site_name}` : ""}
            </div>
          </div>
          <button className="btn-secondary" onClick={() => void signOut()} title="Sign out">
            <LogOut className="h-4 w-4" aria-hidden />
            Sign out
          </button>
        </div>
      </div>
    </header>
  );
}

function Item({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="leading-tight">
      <div className="text-[11px] uppercase tracking-wide text-slate-400">{label}</div>
      <div className="flex items-center">{children}</div>
    </div>
  );
}

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-screen print:block print:h-auto">
      <SideNav />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar />
        <main className="flex-1 overflow-y-auto p-6 print:overflow-visible">{children}</main>
      </div>
    </div>
  );
}
