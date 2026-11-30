import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, Building2, CalendarClock, ChevronRight, Clock, HeartPulse, Info, LogOut, Menu, X } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { api, type Status } from "../api";
import { useAuth } from "../auth";
import { SECTIONS, crumbs, visibleNav } from "../nav";
import { ConcernButton } from "./Concern";

export function useStatus() {
  return useQuery({ queryKey: ["status"], queryFn: () => api<Status>("/api/meta/status"), refetchInterval: 1500 });
}

export interface CareTeam {
  site: string; unit: string; mode: string; shift: string;
  staff: { name: string; initials: string; role: string }[];
  counts: Record<string, number>;
}
export function useCareTeam() {
  return useQuery({ queryKey: ["care-team"], queryFn: () => api<CareTeam>("/api/care-team"), refetchInterval: 4000 });
}

const MODE_STYLE: Record<string, string> = {
  silent: "bg-slate-100 text-slate-700 ring-slate-200",
  live: "bg-mint-soft text-brand-700 ring-brand-100",
  paused: "bg-[#fbf4e2] text-amber-800 ring-amber-200",
};
const MODE_LABEL: Record<string, string> = { silent: "Silent", live: "Live", paused: "Paused" };

export function ModeBadge({ mode }: { mode: string }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium ring-1 ring-inset ${MODE_STYLE[mode] ?? ""}`}>
      {MODE_LABEL[mode] ?? mode}
    </span>
  );
}

function initialsOf(name: string | undefined): string {
  return (name ?? "").replace("Dr. ", "").split(" ").filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
}

const SIDE_MODE: Record<string, string> = {
  silent: "Silent pilot", live: "Live scores", paused: "Display paused",
};

function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  const { me, signOut } = useAuth();
  const { data: team } = useCareTeam();
  const [menu, setMenu] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  // Close the account menu on a click outside it or on Escape
  useEffect(() => {
    if (!menu) return;
    const onDown = (e: MouseEvent) => { if (!menuRef.current?.contains(e.target as Node)) setMenu(false); };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setMenu(false); };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); document.removeEventListener("keydown", onKey); };
  }, [menu]);
  const items = visibleNav(me?.permissions ?? []).filter((i) => i.path !== "/about");
  const counts = team?.counts ?? {};
  return (
    <nav className="flex h-full w-64 shrink-0 flex-col bg-forest text-[#e6efe8] print:hidden" aria-label="Main">
      <Link to="/" onClick={onNavigate} className="flex items-center gap-3 px-5 pb-5 pt-6">
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-mint-lime text-forest">
          <HeartPulse className="h-5 w-5" strokeWidth={2.4} aria-hidden />
        </span>
        <span className="leading-tight">
          <span className="block text-[17px] font-semibold tracking-tight text-white">Readmission Risk</span>
          <span className="block text-xs text-[#a9c2b6]">Discharge dashboard</span>
        </span>
      </Link>

      {team && (
        <div className="mx-4 mb-4 flex items-start gap-3 rounded-xl border border-white/10 bg-white/[0.04] px-3.5 py-3">
          <Building2 className="mt-0.5 h-4 w-4 shrink-0 text-[#a9c2b6]" aria-hidden />
          <div className="min-w-0 leading-snug">
            <div className="truncate text-sm font-medium text-white">{team.site}</div>
            <div className="truncate text-xs text-[#a9c2b6]">{team.unit}, {SIDE_MODE[team.mode] ?? team.mode}</div>
          </div>
        </div>
      )}

      <div className="flex-1 overflow-y-auto px-3 pb-3">
        {SECTIONS.map((section) => {
          const inSection = items.filter((i) => i.section === section);
          if (!inSection.length) return null;
          return (
            <div key={section} className="mb-4">
              <div className="px-2.5 pb-1.5 text-xs text-[#8fac9f]">{section === "General" ? "Workspace" : section}</div>
              {inSection.map(({ path, label, icon: Icon }) => (
                <NavLink key={path} to={path} end={path === "/"} onClick={onNavigate} aria-label={counts[path] !== undefined ? `${label}, ${counts[path]}` : label}
                  className={({ isActive }) =>
                    `mb-0.5 flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-sm transition-colors ${
                      isActive ? "bg-mint font-medium text-forest" : "text-[#d4e2da] hover:bg-white/[0.07] hover:text-white"}`}>
                  {({ isActive }) => (
                    <>
                      <Icon className="h-[18px] w-[18px] shrink-0" aria-hidden />
                      <span className="flex-1 truncate">{label}</span>
                      {counts[path] !== undefined && (
                        <span className={`min-w-[1.5rem] rounded-md px-1.5 py-px text-center text-xs tabular-nums ${isActive ? "bg-forest/10 text-forest" : "bg-white/10 text-[#d4e2da]"}`}>
                          {counts[path]}
                        </span>
                      )}
                    </>
                  )}
                </NavLink>
              ))}
            </div>
          );
        })}

        {team && team.staff.length > 0 && me?.permissions.includes("worklist.view") && (
          <div className="mt-2 rounded-xl border border-white/10 px-3.5 py-3.5">
            <div className="mb-2.5 text-xs text-[#8fac9f]">Care team on the unit</div>
            <div className="mb-2.5 flex -space-x-1.5">
              {team.staff.slice(0, 5).map((s) => (
                <span key={s.name} title={`${s.name}, ${s.role}`}
                  className="flex h-7 w-7 items-center justify-center rounded-full bg-[#dfe9e2] text-[10px] font-semibold text-forest ring-2 ring-forest">
                  {s.initials}
                </span>
              ))}
            </div>
            <div className="text-[13px] font-medium text-white">{team.unit}</div>
            <div className="mt-1 flex items-center gap-1.5 text-xs text-[#a9c2b6]"><Clock className="h-3.5 w-3.5" aria-hidden />{team.shift}</div>
          </div>
        )}
      </div>

      <div className="border-t border-white/10 px-3 py-3">
        {me?.permissions.includes("about.view") && (
          <NavLink to="/about" onClick={onNavigate}
            className={({ isActive }) => `mb-1 flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-sm ${isActive ? "bg-mint font-medium text-forest" : "text-[#d4e2da] hover:bg-white/[0.07]"}`}>
            <Info className="h-[18px] w-[18px]" aria-hidden />
            About this model
          </NavLink>
        )}
        <div className="relative" ref={menuRef}>
          <button onClick={() => setMenu(!menu)} aria-expanded={menu}
            className="flex w-full items-center gap-3 rounded-xl px-2.5 py-2 text-left hover:bg-white/[0.07]">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-mint-lime text-xs font-semibold text-forest">{initialsOf(me?.display_name)}</span>
            <span className="min-w-0 flex-1 leading-tight">
              <span className="block truncate text-sm font-medium text-white">{me?.display_name}</span>
              <span className="block truncate text-xs text-[#a9c2b6]">{me?.role_label}</span>
            </span>
            <ChevronRight className={`h-4 w-4 text-[#a9c2b6] transition-transform ${menu ? "-rotate-90" : ""}`} aria-hidden />
          </button>
          {menu && (
            <div className="absolute bottom-full left-0 right-0 mb-2 rounded-xl border border-slate-200 bg-white p-1.5 text-slate-800 shadow-lg">
              <div className="px-2.5 py-2 text-xs text-slate-500">
                Signed in as {me?.username}{me?.site_name ? `, ${me.site_name}` : ""}
              </div>
              <button disabled={leaving} onClick={() => { setLeaving(true); void signOut(); }}
                className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-sm hover:bg-slate-100 disabled:opacity-60">
                <LogOut className="h-4 w-4" aria-hidden />{leaving ? "Signing out" : "Sign out and switch account"}
              </button>
            </div>
          )}
        </div>
      </div>
    </nav>
  );
}

function TopBar({ onMenu }: { onMenu: () => void }) {
  const { data: status } = useStatus();
  const { pathname } = useLocation();
  const trail = crumbs(pathname);
  return (
    <header className="bg-white">
      <div role="note" className="flex flex-wrap items-center justify-center gap-x-3 gap-y-0.5 bg-risk-high-bg px-4 py-1.5 text-xs font-medium text-risk-high">
        <span className="inline-flex items-center gap-1.5">
          <AlertTriangle className="h-3.5 w-3.5" aria-hidden />
          {status?.banner ?? "Simulation only. Not for clinical use."}
        </span>
        {status?.standin_warning && <span className="rounded bg-risk-high px-1.5 py-px text-white">{status.standin_warning}</span>}
      </div>
      <div className="flex items-center gap-3 border-b border-slate-200 px-5 py-3 md:px-8 print:hidden">
        <button className="btn-ghost md:hidden" onClick={onMenu} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
        <ol className="flex min-w-0 items-center gap-2 text-sm text-slate-500">
          {trail.map((c, i) => (
            <li key={c} className={`min-w-0 items-center gap-2 ${i === trail.length - 1 ? "flex" : "hidden sm:flex"}`}>
              {i > 0 && <span className="hidden text-slate-300 sm:inline" aria-hidden>/</span>}
              <span className={`truncate ${i === trail.length - 1 ? "font-medium text-slate-900" : ""}`}>{c}</span>
            </li>
          ))}
        </ol>
        <div className="ml-auto flex items-center gap-2.5">
          {status && (
            <>
              <span className="hidden items-center gap-1.5 rounded-lg border border-brand-100 bg-mint-soft px-2.5 py-1.5 text-xs font-medium text-brand-700 lg:inline-flex"
                title={`Model ${status.model_version}, settings version ${status.settings_version}`}>
                Model {status.model_version}
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-700" title="Simulated hospital time">
                <CalendarClock className="h-3.5 w-3.5 text-slate-500" aria-hidden />
                <span className="whitespace-nowrap tabular-nums">Day {status.sim.day}, {String(status.sim.hour_of_day).padStart(2, "0")}:00</span>
                {status.sim.playing && <span className="ml-0.5 h-1.5 w-1.5 animate-pulse rounded-full bg-brand-500" title="Clock running" />}
              </span>
            </>
          )}
          <ConcernButton compact />
        </div>
      </div>
    </header>
  );
}

export default function Layout({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  useEffect(() => { main.current?.scrollTo(0, 0); }, [pathname]);
  return (
    <div className="flex h-screen print:block print:h-auto">
      <div className="hidden md:flex"><SideNav /></div>
      {open && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <SideNav onNavigate={() => setOpen(false)} />
          <button className="flex-1 bg-forest/40" onClick={() => setOpen(false)} aria-label="Close menu">
            <X className="ml-auto mr-4 mt-4 h-6 w-6 text-white" />
          </button>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar onMenu={() => setOpen(true)} />
        <main ref={main} className="flex-1 overflow-y-auto px-5 py-7 md:px-8 print:overflow-visible">
          <div className="mx-auto max-w-[1440px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
