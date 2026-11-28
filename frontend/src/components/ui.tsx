import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Info, X } from "lucide-react";
import { useState, type ReactNode } from "react";
import { api } from "../api";

/* ---------- formatting ---------- */
export const pct = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? "n/a" : `${(v * 100).toFixed(digits)}%`;
export const pctPoints = (v: number | null | undefined, digits = 1) =>
  v === null || v === undefined ? "n/a" : `${v.toFixed(digits)}%`;
export const num = (v: number | null | undefined, digits = 3) =>
  v === null || v === undefined ? "n/a" : v.toFixed(digits);
export const signed = (v: number | null | undefined, digits = 3) =>
  v === null || v === undefined ? "n/a" : `${v > 0 ? "+" : ""}${v.toFixed(digits)}`;
export function hourLabel(h: number | null | undefined): string {
  if (h === null || h === undefined) return "n/a";
  return `Day ${Math.floor(h / 24)}, ${String(h % 24).padStart(2, "0")}:00`;
}
export function fmtValue(v: number | null | undefined, format: string): string {
  if (format === "pct") return pct(v);
  if (format === "x") return v === null || v === undefined ? "n/a" : `${v.toFixed(2)}x`;
  if (format === "pts") return v === null || v === undefined ? "n/a" : `${v.toFixed(1)} pts`;
  return num(v);
}

/* ---------- status ---------- */
const STATUS: Record<string, { cls: string; label: string }> = {
  green: { cls: "bg-emerald-100 text-emerald-800 ring-emerald-200", label: "On target" },
  amber: { cls: "bg-amber-100 text-amber-800 ring-amber-200", label: "Warning" },
  red: { cls: "bg-red-100 text-red-800 ring-red-200", label: "Missed" },
  na: { cls: "bg-slate-100 text-slate-500 ring-slate-200", label: "Not enough data" },
  info: { cls: "bg-sky-50 text-sky-800 ring-sky-200", label: "Reported" },
  too_small: { cls: "bg-slate-100 text-slate-500 ring-slate-200", label: "Too small to judge" },
  off: { cls: "bg-slate-100 text-slate-500 ring-slate-200", label: "Off" },
};
export function StatusPill({ status, label }: { status: string | null | undefined; label?: string }) {
  const s = STATUS[status ?? "na"] ?? STATUS.na;
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${s.cls}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${status === "green" ? "bg-emerald-500" : status === "amber" ? "bg-amber-500" : status === "red" ? "bg-red-500" : "bg-slate-400"}`} />
      {label ?? s.label}
    </span>
  );
}

const BAND: Record<string, string> = {
  High: "bg-red-50 text-red-800 ring-red-200",
  Moderate: "bg-amber-50 text-amber-800 ring-amber-200",
  Low: "bg-slate-100 text-slate-700 ring-slate-200",
};
export function BandBadge({ band }: { band: string | null }) {
  if (!band) return <span className="text-xs text-slate-400">Hidden</span>;
  return <span className={`rounded px-2 py-0.5 text-xs font-semibold ring-1 ring-inset ${BAND[band]}`}>{band}</span>;
}

/* ---------- layout ---------- */
export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
        {subtitle && <div className="mt-0.5 max-w-3xl text-sm text-slate-500">{subtitle}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Section({ title, children, actions, className = "" }: { title?: ReactNode; children: ReactNode; actions?: ReactNode; className?: string }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-2.5">
          <h2 className="text-sm font-semibold text-slate-800">{title}</h2>
          {actions}
        </div>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export function Stat({ label, value, sub, status }: { label: string; value: ReactNode; sub?: ReactNode; status?: string }) {
  return (
    <div className="card p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
        {status && <StatusPill status={status} />}
      </div>
      <div className="mt-1 text-2xl font-semibold tabular-nums text-slate-900">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-slate-500">{sub}</div>}
    </div>
  );
}

export function Note({ children, tone = "info" }: { children: ReactNode; tone?: "info" | "warn" | "danger" | "ok" }) {
  const cls = {
    info: "border-sky-200 bg-sky-50 text-sky-900",
    warn: "border-amber-200 bg-amber-50 text-amber-900",
    danger: "border-red-200 bg-red-50 text-red-900",
    ok: "border-emerald-200 bg-emerald-50 text-emerald-900",
  }[tone];
  return (
    <div className={`flex gap-2 rounded-md border px-3 py-2 text-sm ${cls}`}>
      <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <div>{children}</div>
    </div>
  );
}

export function Tip({ text }: { text: string }) {
  return (
    <span className="group relative inline-flex align-middle">
      <Info className="h-3.5 w-3.5 cursor-help text-slate-400" aria-label={text} />
      <span className="pointer-events-none absolute left-1/2 top-5 z-20 hidden w-64 -translate-x-1/2 rounded-md bg-slate-900 px-2.5 py-1.5 text-xs font-normal normal-case tracking-normal text-white shadow-lg group-hover:block">
        {text}
      </span>
    </span>
  );
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { key: T; label: string }[]; value: T; onChange: (t: T) => void }) {
  return (
    <div className="flex flex-wrap gap-1 border-b border-slate-200">
      {tabs.map((t) => (
        <button key={t.key} onClick={() => onChange(t.key)}
          className={`-mb-px border-b-2 px-3 py-2 text-sm ${value === t.key ? "border-brand-600 font-medium text-brand-700" : "border-transparent text-slate-500 hover:text-slate-800"}`}>
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  return (
    <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-slate-900/40 p-4 pt-20" onClick={onClose}>
      <div className={`card w-full ${wide ? "max-w-2xl" : "max-w-lg"}`} onClick={(e) => e.stopPropagation()} role="dialog" aria-label={title}>
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
          <h2 className="text-sm font-semibold">{title}</h2>
          <button className="text-slate-400 hover:text-slate-700" onClick={onClose} aria-label="Close"><X className="h-4 w-4" /></button>
        </div>
        <div className="p-4">{children}</div>
      </div>
    </div>
  );
}

export function Loading() {
  return <div className="py-10 text-center text-sm text-slate-500">Loading</div>;
}

export function ErrorText({ error }: { error: unknown }) {
  if (!error) return null;
  return <p className="text-sm text-red-700">{error instanceof Error ? error.message : String(error)}</p>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-md border border-dashed border-slate-200 py-8 text-center text-sm text-slate-500">{children}</div>;
}

/* ---------- data hooks ---------- */
export function useApi<T>(key: unknown[], path: string | null, refetch = 0) {
  return useQuery({
    queryKey: key,
    queryFn: () => api<T>(path as string),
    enabled: path !== null,
    refetchInterval: refetch || false,
  });
}

/** A POST that refreshes every query when it succeeds. */
export function useAction<B = unknown, R = unknown>() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ path, body, method }: { path: string; body?: B; method?: string }) =>
      api<R>(path, { method: method ?? "POST", body: body ?? {} }),
    onSuccess: () => void qc.invalidateQueries(),
  });
}

export interface SiteOption { id: number; name: string }
export function useSites() {
  return useApi<{ id: number; site_id: number; site: string; name: string; is_pilot: boolean }[]>(["units"], "/api/units");
}

export function SiteSelect({ value, onChange, allowAll }: { value: number | null; onChange: (v: number | null) => void; allowAll?: boolean }) {
  const { data } = useSites();
  if (!data || data.length <= 1) return null;
  return (
    <select className="input w-60" value={value ?? ""} aria-label="Site"
      onChange={(e) => onChange(e.target.value === "" ? null : Number(e.target.value))}>
      {allowAll && <option value="">All sites</option>}
      {data.map((u) => <option key={u.site_id} value={u.site_id}>{u.site}</option>)}
    </select>
  );
}

export function WindowToggle({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  return (
    <div className="inline-flex rounded-md border border-slate-300 bg-white p-0.5 text-sm">
      {[["rolling", "Rolling 30 days"], ["cumulative", "Since start"]].map(([k, l]) => (
        <button key={k} onClick={() => onChange(k)}
          className={`rounded px-2.5 py-1 ${value === k ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-50"}`}>{l}</button>
      ))}
    </div>
  );
}

/** A reason box that any change needs before it can be applied. */
export function ReasonField({ value, onChange, label = "Reason (required)" }: { value: string; onChange: (v: string) => void; label?: string }) {
  return (
    <div>
      <label className="label">{label}</label>
      <input className="input" value={value} onChange={(e) => onChange(e.target.value)} placeholder="Why is this change being made?" />
    </div>
  );
}

export function useToggle(initial = false): [boolean, () => void, (v: boolean) => void] {
  const [v, setV] = useState(initial);
  return [v, () => setV((x) => !x), setV];
}

export function downloadUrl(path: string) {
  const a = document.createElement("a");
  a.href = path;
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
}
