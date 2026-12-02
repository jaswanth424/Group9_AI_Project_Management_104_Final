import { Download, Printer } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../auth";
import { Bars } from "../components/charts";
import { Loading, Note, PageHeader, Section, SiteSelect, Stat, StatusPill, Tabs, downloadUrl, hourLabel, num, pct, pctPoints, useApi } from "../components/ui";
import { dayFromIso, isoFromDay } from "../dates";
import { count } from "../text";

/* eslint-disable @typescript-eslint/no-explicit-any */
type R = any;

function Period({ from, to, setFrom, setTo }: { from: string; to: string; setFrom: (v: string) => void; setTo: (v: string) => void }) {
  return (
    <div className="flex items-end gap-2">
      <div><label className="label" htmlFor="from-date">From</label><input id="from-date" className="input w-40" type="date" min={isoFromDay(0)}
        value={from ? isoFromDay(Number(from)) : ""} onChange={(e) => { const d = dayFromIso(e.target.value); setFrom(d === null ? "" : String(Math.max(d, 0))); }} /></div>
      <div><label className="label" htmlFor="to-date">To</label><input id="to-date" className="input w-40" type="date" min={isoFromDay(0)}
        value={to ? isoFromDay(Number(to)) : ""} onChange={(e) => { const d = dayFromIso(e.target.value); setTo(d === null ? "" : String(Math.max(d, 0))); }} /></div>
    </div>
  );
}

function Performance() {
  const [site, setSite] = useState<number | null>(1);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const q = new URLSearchParams();
  if (site) q.set("site_id", String(site));
  if (from) q.set("from_day", from);
  if (to) q.set("to_day", to);
  const { data: r } = useApi<R>(["perf", site, from, to], `/api/admin/reports/performance?${q}`);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3 print:hidden">
        <SiteSelect value={site} onChange={setSite} allowAll />
        <Period from={from} to={to} setFrom={setFrom} setTo={setTo} />
        <button className="btn-secondary" onClick={() => downloadUrl(`/api/admin/reports/performance?${q}&format=csv`)}><Download className="h-4 w-4" />CSV</button>
        <button className="btn-secondary" onClick={() => window.print()}><Printer className="h-4 w-4" />Print or save as PDF</button>
      </div>
      {!r ? <Loading /> : (
        <>
          <div className="text-sm text-slate-600">{r.site}, discharges from {hourLabel(r.from_hour)} to {hourLabel(r.to_hour)}. Model {r.model_version}, weight {r.weight}. {count(r.n_discharges, "discharge")}, {count(r.n_outcomes, "outcome")} arrived, {count(r.positives, "early readmission")}.</div>
          <Note tone="warn">{r.wording}</Note>
          {r.is_standin && <p className="text-xs text-slate-500">Results from the current model build. The validated model gives recall 0.489, AUC 0.66 and 29.1% flagged.</p>}
          {!r.enough && <Note>Not enough outcomes in this period for firm conclusions.</Note>}
          <Section title="Model measures">
            <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr><th className="th">Measure</th><th className="th text-right">Value</th><th className="th">Original target</th><th className="th">Revised target (CR-001)</th><th className="th text-right">Test-set baseline</th></tr></thead>
              <tbody className="divide-y divide-slate-100">{r.measures.map((m: R) => {
                const name = m.measure.toLowerCase();
                const isPct = name.includes("recall") || name.includes("precision");
                const f = (v: number | null) => isPct ? pct(v) : m.measure.startsWith("Share") ? pctPoints(v) : num(v);
                return <tr key={m.measure}><td className="td">{m.measure}</td><td className="td text-right tabular-nums">{f(m.value)}</td><td className="td text-xs">{m.original_target}</td><td className="td text-xs">{m.approved_target}</td><td className="td text-right tabular-nums text-xs">{f(m.baseline)}</td></tr>;
              })}</tbody>
            </table>
            </div>
          </Section>
          {!r.summary_only && (
            <div className="grid gap-4 lg:grid-cols-2">
              {r.confusion && <Section title="Confusion table">
                <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className="th">Actual \ predicted</th>{["Not readmitted", "Within 30 days", "After 30 days"].map((c) => <th key={c} className="th text-right">{c}</th>)}</tr></thead>
                  <tbody>{r.confusion.map((row: number[], i: number) => <tr key={i}><td className="td">{["Not readmitted", "Within 30 days", "After 30 days"][i]}</td>{row.map((v, j) => <td key={j} className="td text-right tabular-nums">{v}</td>)}</tr>)}</tbody></table></div>
                <p className="mt-2 text-xs text-slate-500">Calibration slope {num(r.calibration?.slope, 2)} (rule 0.8 to 1.2).</p>
              </Section>}
              <Section title="Data drift (PSI)">
                <div className="overflow-x-auto"><table className="w-full text-sm"><tbody className="divide-y divide-slate-100">{r.drift.map((d: R) => <tr key={d.field}><td className="td">{d.label}</td><td className="td text-right tabular-nums">{num(d.psi)}</td><td className="td"><StatusPill status={d.status} /></td></tr>)}</tbody></table></div>
              </Section>
              {r.fairness.map((g: R) => (
                <Section key={g.field} title={`Fairness: ${g.label}`}>
                  <div className="overflow-x-auto"><table className="w-full text-sm"><tbody className="divide-y divide-slate-100">{g.rows.map((x: R) => (
                    <tr key={x.value}><td className="td">{x.value}</td><td className="td text-right tabular-nums">{x.status === "too_small" ? "" : pct(x.recall)}</td><td className="td text-right text-xs">{x.gap_points === null || x.status === "too_small" ? "" : `${x.gap_points.toFixed(1)} pts`}</td><td className="td"><StatusPill status={x.status} /></td></tr>
                  ))}</tbody></table></div>
                </Section>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Usage() {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const q = new URLSearchParams();
  if (from) q.set("from_day", from);
  if (to) q.set("to_day", to);
  const { data: u } = useApi<R>(["usage", from, to], `/api/admin/reports/usage?${q}`);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3 print:hidden">
        <Period from={from} to={to} setFrom={setFrom} setTo={setTo} />
        <button className="btn-secondary" onClick={() => downloadUrl(`/api/admin/reports/usage?${q}&format=csv`)}><Download className="h-4 w-4" />CSV</button>
        <button className="btn-secondary" onClick={() => window.print()}><Printer className="h-4 w-4" />Print or save as PDF</button>
      </div>
      {!u ? <Loading /> : (
        <>
          <div className="text-sm text-slate-600">From {hourLabel(u.from_hour)} to {hourLabel(u.to_hour)}, current run.</div>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Stat label="Reviews" value={u.reviews_total} sub="By the discharge nurses" />
            <Stat label="Override rate" value={pctPoints(u.override_rate)} sub="Share of reviews that disagreed" />
            <Stat label="Time to review" value={u.median_hours_to_review === null ? "n/a" : `${u.median_hours_to_review.toFixed(0)} h`} sub={u.p90_hours_to_review === null ? "" : `90th percentile ${u.p90_hours_to_review.toFixed(0)} h`} />
            <Stat label="Follow-ups completed" value={`${u.follow_ups_done} of ${u.follow_ups}`} />
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Section title="Activity by role">
              <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className="th">Role</th><th className="th text-right">Active users</th><th className="th text-right">Sign-ins</th><th className="th text-right">Score views</th><th className="th text-right">Actions</th></tr></thead>
                <tbody className="divide-y divide-slate-100">{u.roles.map((r: R) => <tr key={r.role}><td className="td">{r.role_label}</td><td className="td text-right">{r.active_users}</td><td className="td text-right">{r.sign_ins}</td><td className="td text-right">{r.score_views}</td><td className="td text-right">{r.actions}</td></tr>)}</tbody></table></div>
            </Section>
            <Section title="Disagree reasons">
              {Object.keys(u.disagree_reasons).length ? <Bars rows={Object.entries(u.disagree_reasons).map(([label, value]) => ({ label, value: value as number }))} /> : <p className="text-sm text-slate-500">None in this period.</p>}
            </Section>
            <Section title="Concerns by category">
              {u.concerns.length ? <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr><th className="th">Category</th><th className="th text-right">Count</th><th className="th text-right">Triaged on time</th><th className="th text-right">Answered on time</th></tr></thead>
                <tbody className="divide-y divide-slate-100">{u.concerns.map((c: R) => <tr key={c.category}><td className="td capitalize">{c.category.replace("_", " ")}</td><td className="td text-right">{c.count}</td><td className="td text-right">{c.triaged_on_time}</td><td className="td text-right">{c.answered_on_time}</td></tr>)}</tbody></table></div>
                : <p className="text-sm text-slate-500">None in this period.</p>}
            </Section>
            <Section title="Settings changes">
              {Array.isArray(u.settings_changes) ? (u.settings_changes.length ? <ul className="space-y-1 text-sm">{u.settings_changes.map((v: R) => <li key={v.version}><span className="font-mono">v{v.version}</span> {hourLabel(v.hour)}: {v.reason}</li>)}</ul> : <p className="text-sm text-slate-500">None in this period.</p>)
                : <p className="text-sm">{u.settings_changes} changes</p>}
            </Section>
          </div>
          {u.reviews_per_day.length > 0 && <Section title="Reviews per day"><Bars rows={u.reviews_per_day.slice(-30).map((d: R) => ({ label: d.date, value: d.reviews }))} /></Section>}
        </>
      )}
    </div>
  );
}

export default function ReportsPage() {
  const { can } = useAuth();
  const tabs = [
    can("reports.performance") && { key: "performance", label: "Performance" },
    can("reports.usage") && { key: "usage", label: "Usage" },
  ].filter(Boolean) as { key: string; label: string }[];
  const [tab, setTab] = useState(tabs[0]?.key ?? "performance");
  return (
    <div className="max-w-6xl space-y-4">
      <PageHeader title="Reports" subtitle="Performance and usage of the system. Exports and report views are logged." />
      <div className="print:hidden"><Tabs tabs={tabs} value={tab} onChange={setTab} /></div>
      {tab === "performance" ? <Performance /> : <Usage />}
    </div>
  );
}
