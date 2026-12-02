import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardPen, Info, X, type LucideIcon } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { api } from "../api";
import { shortClock } from "../dates";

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
  return shortClock(h);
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
  info: { cls: "bg-mint-soft text-brand-700 ring-brand-100", label: "Reported" },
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

const BAND: Record<string, { pill: string; dot: string }> = {
  High: { pill: "bg-risk-high-bg text-risk-high", dot: "bg-risk-high" },
  Moderate: { pill: "bg-risk-mod-bg text-risk-mod", dot: "bg-risk-mod" },
  Low: { pill: "bg-risk-low-bg text-risk-low", dot: "bg-risk-low" },
};
export const BAND_BAR: Record<string, string> = { High: "bg-risk-high-bar", Moderate: "bg-risk-mod-bar", Low: "bg-risk-low-bar" };
export function BandBadge({ band, size = "sm" }: { band: string | null; size?: "sm" | "md" }) {
  if (!band) return <span className="text-xs text-slate-400">Hidden</span>;
  const b = BAND[band];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md font-medium ${b.pill} ${size === "md" ? "px-2.5 py-1 text-sm" : "px-2 py-0.5 text-xs"}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${b.dot}`} aria-hidden />{band}
    </span>
  );
}

const PRIORITY: Record<string, string> = {
  High: "text-risk-high", Medium: "text-risk-mod", Standard: "text-slate-600",
};
export function PriorityText({ priority, suggested }: { priority: string | null | undefined; suggested?: string | null }) {
  if (priority) return <span className={`text-sm font-medium ${PRIORITY[priority] ?? ""}`}>{priority}</span>;
  if (suggested) return <span className="cursor-help text-sm text-slate-400 underline decoration-dotted underline-offset-4" title="Suggested from the band. The reviewing clinician sets the priority.">{suggested}</span>;
  return <span className="text-xs text-slate-400">Not set</span>;
}

/** Marks a discharge a nurse typed in while the record feed was down. */
export function HandEntryTag() {
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-md bg-[#f3ece1] px-1.5 py-0.5 text-[11px] font-medium text-[#7a5f3c]"
      title="Typed in by a nurse because the discharge was missing from the record feed">
      <ClipboardPen className="h-3 w-3" aria-hidden />Entered by hand
    </span>
  );
}

export function Avatar({ initials, tone = "sage", size = "md" }: { initials: string; tone?: "sage" | "mint" | "sand"; size?: "sm" | "md" | "lg" }) {
  const t = { sage: "bg-slate-100 text-slate-600", mint: "bg-mint-soft text-brand-700", sand: "bg-[#f3ece1] text-[#7a5f3c]" }[tone];
  const z = { sm: "h-7 w-7 text-[11px]", md: "h-9 w-9 text-xs", lg: "h-12 w-12 text-sm" }[size];
  return <span className={`inline-flex shrink-0 items-center justify-center rounded-lg font-semibold ${t} ${z}`} aria-hidden>{initials}</span>;
}

/* ---------- layout ---------- */
export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-[28px] font-semibold leading-tight text-slate-900">{title}</h1>
        {subtitle && <div className="mt-1.5 max-w-3xl text-[15px] leading-relaxed text-slate-500">{subtitle}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Section({ title, children, actions, className = "", subtitle }: { title?: ReactNode; children: ReactNode; actions?: ReactNode; className?: string; subtitle?: ReactNode }) {
  return (
    <section className={`card ${className}`}>
      {(title || actions) && (
        <div className="flex flex-wrap items-start justify-between gap-2 px-5 pb-1 pt-4">
          <div>
            <h2 className="text-[16px] font-semibold text-slate-900">{title}</h2>
            {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
          </div>
          {actions}
        </div>
      )}
      <div className="p-5">{children}</div>
    </section>
  );
}

export function Stat({ label, value, sub, status, icon: Icon, tone }: {
  label: string; value: ReactNode; sub?: ReactNode; status?: string;
  icon?: LucideIcon; tone?: "high" | "mint";
}) {
  return (
    <div className={`rounded-2xl border p-5 ${tone === "mint" ? "border-brand-100 bg-mint-soft" : "border-slate-200 bg-white"}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="text-sm font-medium text-slate-600">{label}</div>
        {status ? <StatusPill status={status} /> : Icon && (
          <span className={`flex h-8 w-8 items-center justify-center rounded-lg border ${tone === "high" ? "border-risk-high-bg bg-risk-high-bg/60 text-risk-high" : "border-slate-200 bg-white text-slate-500"}`}>
            <Icon className="h-4 w-4" aria-hidden />
          </span>
        )}
      </div>
      <div className="mt-2 text-[30px] font-semibold leading-none tabular-nums text-slate-900">{value}</div>
      {sub && <div className="mt-2 text-[13px] text-slate-500">{sub}</div>}
    </div>
  );
}

export function Note({ children, tone = "info", icon: Icon }: { children: ReactNode; tone?: "info" | "warn" | "danger" | "ok"; icon?: LucideIcon }) {
  const cls = {
    info: "border-brand-100 bg-mint-soft text-slate-800",
    warn: "border-amber-200 bg-[#fbf4e2] text-amber-900",
    danger: "border-red-200 bg-red-50 text-red-900",
    ok: "border-emerald-200 bg-emerald-50 text-emerald-900",
  }[tone];
  const I = Icon ?? Info;
  return (
    <div className={`flex gap-2.5 rounded-xl border px-4 py-3 text-sm leading-relaxed ${cls}`}>
      <I className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

/** An info icon that shows a short explanation on hover or keyboard focus. The text is drawn
 *  on top of the page, so table edges and scrolling cards never cut it off. */
export function Tip({ text }: { text: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const [pos, setPos] = useState<{ left: number; top: number; above: boolean } | null>(null);
  const show = () => {
    const r = ref.current?.getBoundingClientRect();
    if (!r) return;
    const width = Math.min(288, window.innerWidth - 24);
    const left = Math.max(12, Math.min(r.left + r.width / 2 - width / 2, window.innerWidth - width - 12));
    const above = r.bottom + 140 > window.innerHeight;
    setPos({ left, top: above ? r.top - 8 : r.bottom + 8, above });
  };
  const hide = () => setPos(null);
  useEffect(() => {
    if (!pos) return;
    window.addEventListener("scroll", hide, true);
    return () => window.removeEventListener("scroll", hide, true);
  }, [pos]);
  return (
    <span ref={ref} className="ml-1 inline-flex align-middle" tabIndex={0} role="button" aria-label={text}
      onMouseEnter={show} onMouseLeave={hide} onFocus={show} onBlur={hide}>
      <Info className="h-3.5 w-3.5 cursor-help text-slate-400" aria-hidden />
      {pos && createPortal(
        <span role="tooltip" style={{ left: pos.left, top: pos.top, width: Math.min(288, window.innerWidth - 24) }}
          className={`pointer-events-none fixed z-[60] whitespace-normal break-words rounded-lg bg-forest px-3 py-2 text-left text-xs font-normal normal-case leading-relaxed tracking-normal text-white shadow-lg ${pos.above ? "-translate-y-full" : ""}`}>
          {text}
        </span>, document.body)}
    </span>
  );
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { key: T; label: ReactNode; count?: number }[]; value: T; onChange: (t: T) => void }) {
  return (
    <div className="flex flex-wrap gap-1 rounded-xl bg-slate-100 p-1" role="tablist">
      {tabs.map((t) => (
        <button key={t.key} role="tab" aria-selected={value === t.key} onClick={() => onChange(t.key)}
          className={`flex flex-1 items-center justify-center gap-2 whitespace-nowrap rounded-lg px-3 py-1.5 text-sm transition-colors ${value === t.key ? "bg-white font-medium text-slate-900 shadow-[0_1px_2px_rgba(20,40,30,0.08)]" : "text-slate-500 hover:text-slate-800"}`}>
          {t.label}
          {t.count !== undefined && <span className="text-xs text-slate-400">{t.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function Modal({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-forest/30 p-4 pt-20 backdrop-blur-[2px]" onClick={onClose}>
      <div className={`card w-full shadow-xl ${wide ? "max-w-2xl" : "max-w-lg"}`} onClick={(e) => e.stopPropagation()} role="dialog" aria-label={title}>
        <div className="flex items-center justify-between px-5 pb-1 pt-4">
          <h2 className="text-[16px] font-semibold">{title}</h2>
          <button className="btn-ghost" onClick={onClose} aria-label="Close"><X className="h-4 w-4" /></button>
        </div>
        <div className="p-5 pt-3">{children}</div>
      </div>
    </div>
  );
}

export function Loading() {
  return (
    <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-500" role="status">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-brand-600" aria-hidden />Loading
    </div>
  );
}

export function errorText(error: unknown): string {
  if (!error) return "This could not be loaded. Try again.";
  return error instanceof Error ? error.message : String(error);
}

export function ErrorText({ error }: { error: unknown }) {
  if (!error) return null;
  return <p className="text-sm text-red-700">{errorText(error)}</p>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="rounded-xl border border-dashed border-slate-300 px-4 py-10 text-center text-sm text-slate-500">{children}</div>;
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
    <div className="inline-flex rounded-xl bg-slate-100 p-1 text-sm">
      {[["rolling", "Rolling 30 days"], ["cumulative", "Since start"]].map(([k, l]) => (
        <button key={k} onClick={() => onChange(k)}
          className={`rounded-lg px-3 py-1.5 ${value === k ? "bg-white font-medium text-slate-900 shadow-[0_1px_2px_rgba(20,40,30,0.08)]" : "text-slate-500 hover:text-slate-800"}`}>{l}</button>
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

/** A change that needs a written reason: asks in a dialog, not a browser pop-up. */
export function ReasonDialog({ title, detail, confirm, error, busy, onConfirm, onClose }: {
  title: string; detail?: ReactNode; confirm: string; error?: unknown; busy?: boolean;
  onConfirm: (reason: string) => void; onClose: () => void;
}) {
  const [why, setWhy] = useState("");
  return (
    <Modal title={title} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); onConfirm(why.trim()); }}>
        {detail && <p className="text-sm text-slate-600">{detail}</p>}
        <ReasonField value={why} onChange={setWhy} />
        <ErrorText error={error} />
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={busy || why.trim().length < 3}>{confirm}</button>
        </div>
      </form>
    </Modal>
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
