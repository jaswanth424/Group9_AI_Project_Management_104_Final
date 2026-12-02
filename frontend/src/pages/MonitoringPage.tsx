import { useState } from "react";
import { useAuth } from "../auth";
import { LineChart, Reliability } from "../components/charts";
import { dayLabel } from "../dates";
import {
  Loading, Note, PageHeader, Section, SiteSelect, Stat, StatusPill, WindowToggle, fmtValue, hourLabel, num, pct,
  pctPoints, signed, useApi,
} from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type M = any;

const CLASS = ["Not readmitted", "Within 30 days", "After 30 days"];

export default function MonitoringPage() {
  const { me } = useAuth();
  const [siteId, setSiteId] = useState<number | null>(me?.site_id ?? 1);
  const [win, setWin] = useState("rolling");
  const q = new URLSearchParams({ window: win });
  if (siteId) q.set("site_id", String(siteId));
  const { data: m, isLoading } = useApi<M>(["monitoring", siteId, win], `/api/monitoring?${q}`, 3000);
  if (isLoading || !m) return <Loading />;
  const full = !m.summary_only;
  return (
    <div className="space-y-5">
      <PageHeader
        title="Monitoring"
        subtitle={<>Early readmission means back in hospital within 30 days of discharge. For recall, precision and ROC-AUC, higher is better. Model measures use only patients whose 30-day outcome has arrived. {m.site}, as of {hourLabel(m.as_of_hour)}. Live weight {m.weight}, settings v{m.settings_version}.</>}
        actions={<>{!me?.site_id && <SiteSelect value={siteId} onChange={setSiteId} allowAll />}<WindowToggle value={win} onChange={setWin} /></>}
      />
      <Note tone={m.targets.set === "revised" ? "info" : "warn"}>
        Traffic lights follow the {m.targets.set === "revised" ? "revised targets in CR-001" : "original targets"}. {m.targets.set === "revised"
          ? "The original targets (recall 80%, AUC 0.75) are not met and stay shown beside them."
          : "Revised targets in CR-001 are not approved yet, so most model measures show red against the original targets."}
        {" "}A measure turns red only when its whole uncertainty range misses the target.
      </Note>
      {m.is_standin && <p className="text-xs text-slate-500">Results from the current model build. The validated model gives recall 0.489, AUC 0.66 and 29.1% flagged.</p>}
      {!m.enough && <Note>Not enough outcomes yet ({m.n_outcomes} arrived). Outcomes arrive 30 days after discharge, so model measures appear after the first month.</Note>}

      {m.enough && (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {["recall", "auc", "lift"].map((k) => {
            const r = m.model.find((x: M) => x.key === k);
            if (!r) return null;
            return <Stat key={k} label={r.label} status={r.status} value={fmtValue(r.value, r.format)}
              sub={<>Revised target {r.approved_target.toLowerCase()}. Original {r.original_target.toLowerCase()}.</>} />;
          })}
          <Stat label="Outcomes arrived" value={m.n_outcomes.toLocaleString()} sub={win === "rolling" ? "In the last 30 days" : "Since the pilot started"} />
        </div>
      )}

      <Section title={`Model (${m.n_outcomes.toLocaleString()} outcomes)`}>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead><tr className="border-b border-slate-100">
              <th className="th">Measure</th><th className="th text-right">Value</th><th className="th">95% range</th>
              <th className="th">Original target</th><th className="th">Revised target (CR-001)</th>
              <th className="th text-right">Test-set baseline</th><th className="th text-right">Change</th><th className="th">Status</th>
            </tr></thead>
            <tbody className="divide-y divide-slate-100">
              {m.model.map((r: M) => (
                <tr key={r.key}>
                  <td className="td font-medium">{r.label}{r.note && <div className="text-xs font-normal text-slate-500">{r.note}</div>}</td>
                  <td className="td text-right tabular-nums">{fmtValue(r.value, r.format)}</td>
                  <td className="td text-xs text-slate-500">{r.ci ? `${fmtValue(r.ci[0], r.format)} to ${fmtValue(r.ci[1], r.format)}` : ""}</td>
                  <td className="td text-xs">{r.original_target}</td>
                  <td className="td text-xs">{r.approved_target}</td>
                  <td className="td text-right tabular-nums text-xs">{fmtValue(r.baseline, r.format)}</td>
                  <td className="td text-right tabular-nums text-xs">{r.format === "pct" ? signed(r.change !== null ? r.change * 100 : null, 1) + (r.change !== null ? " pts" : "") : signed(r.change)}</td>
                  <td className="td"><StatusPill status={r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      {full && m.trend?.length > 1 && (
        <Section title="Rolling 30-day trend">
          <LineChart
            xLabel="Outcome date" xFormat={dayLabel} yMax={1}
            yFormat={(v) => `${Math.round(v * 100)}%`}
            series={[
              { key: "recall", label: "Recall", color: "#1f6b55", points: m.trend.map((p: M) => ({ x: p.day, y: p.recall })) },
              { key: "precision", label: "Precision", color: "#c0583f", points: m.trend.map((p: M) => ({ x: p.day, y: p.precision })) },
              { key: "flag", label: "Share flagged", color: "#6a7971", dashed: true, points: m.trend.map((p: M) => ({ x: p.day, y: p.pct_flagged / 100 })) },
              { key: "auc", label: "ROC-AUC", color: "#b0811f", points: m.trend.map((p: M) => ({ x: p.day, y: p.auc })) },
            ]}
            refLines={[{ y: m.targets.recall_min, label: `Recall target ${Math.round(m.targets.recall_min * 100)}%`, color: "#0f766e" }]}
            markers={(m.weight_changes ?? []).filter((w: M) => w.version > 1).map((w: M) => ({ x: Math.floor((w.hour + 720) / 24), label: `Weight ${w.weight}` }))}
          />
          <p className="mt-2 text-xs text-slate-500">Dotted ochre lines mark a weight change, placed where outcomes for discharges scored after it begin to arrive.</p>
        </Section>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {full && m.confusion && (
          <Section title="Three-class confusion table">
            <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr><th className="th">Actual \ predicted</th>{CLASS.map((c) => <th key={c} className="th text-right">{c}</th>)}</tr></thead>
              <tbody>{m.confusion.map((row: number[], i: number) => (
                <tr key={i} className="border-t border-slate-100"><td className="td font-medium">{CLASS[i]}</td>
                  {row.map((v, j) => <td key={j} className={`td text-right tabular-nums ${i === j ? "font-semibold" : ""} ${i === 1 && j !== 1 ? "text-red-700" : ""}`}>{v}</td>)}</tr>
              ))}</tbody>
            </table>
            </div>
            {m.missed?.positives > 0 && (
              <p className="mt-2 text-xs text-slate-600">Of {m.missed.positives} early readmissions, {m.missed.as_gt30} were predicted {">"}30 (right patient, wrong timing) and {m.missed.as_no} were predicted NO.</p>
            )}
          </Section>
        )}
        <Section title="Calibration" actions={<StatusPill status={m.calibration.status} />}>
          <div className="flex flex-wrap items-start gap-4">
            {full && m.calibration.bins?.length > 0 && <Reliability bins={m.calibration.bins} />}
            <div className="space-y-1 text-sm">
              <div>Slope: <span className="font-semibold tabular-nums">{num(m.calibration.slope, 2)}</span></div>
              <div className="text-xs text-slate-500">Rule: {m.calibration.rule}</div>
              <div className="text-xs text-slate-500">Held-out baseline slope: {num(m.calibration.baseline_slope, 2)}</div>
              <div className="text-xs text-slate-500">Mean relative score {pct(m.calibration.mean_predicted)} against an observed rate of {pct(m.calibration.observed)}. Class weighting inflates the score, which is why it is shown as relative.</div>
            </div>
          </div>
        </Section>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Data quality" actions={<StatusPill status={m.data_quality.status} />}>
          <p className="mb-2 text-xs text-slate-500">{m.data_quality.rule}</p>
          {full && m.data_quality.fields.length > 0 && (
            <div className="overflow-x-auto">
            <table className="w-full text-sm [&_td]:px-2 [&_th]:px-2">
              <thead><tr><th className="th">Field</th><th className="th text-right">Missing</th><th className="th text-right">Training</th><th className="th text-right">Rise</th><th className="th" /></tr></thead>
              <tbody className="divide-y divide-slate-100">{m.data_quality.fields.map((f: M) => (
                <tr key={f.field}><td className="td">{f.label}</td><td className="td text-right tabular-nums">{pctPoints(f.missing_pct)}</td>
                  <td className="td text-right tabular-nums text-slate-500">{pctPoints(f.baseline_pct)}</td>
                  <td className="td text-right tabular-nums">{signed(f.rise_points, 1)}</td><td className="td"><StatusPill status={f.status} /></td></tr>
              ))}</tbody>
            </table>
            </div>
          )}
          <p className="mt-2 text-xs text-slate-500">Records with a category the model never saw in training: {pctPoints(m.data_quality.unseen_pct)}</p>
        </Section>
        <Section title="Data drift (PSI against the training baseline)">
          <p className="mb-2 text-xs text-slate-500">{m.drift_rule}</p>
          <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <tbody className="divide-y divide-slate-100">{m.drift.map((d: M) => (
              <tr key={d.field}><td className="td">{d.label}</td><td className="td text-right tabular-nums">{num(d.psi)}</td><td className="td"><StatusPill status={d.status} /></td></tr>
            ))}</tbody>
          </table>
          </div>
        </Section>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Coverage" value={pctPoints(m.coverage.pct)} status={m.coverage.status}
          sub={`${m.coverage.scored} of ${m.coverage.eligible} discharges scored. Target ${m.coverage.target}%`} />
        <Stat label="Scoring time (p95)" value={m.system.latency_p95_ms === null ? "n/a" : `${(m.system.latency_p95_ms / 1000).toFixed(2)} s`}
          status={m.system.latency_status} sub={`Limit ${m.system.limit_ms / 1000} s for 95% of scores`} />
        <Stat label="Feed uptime" value={pctPoints(m.system.uptime_pct)} status={m.system.feed_status}
          sub={`${m.system.outage_hours} hours of outage in this window`} />
        <Stat label="Load test" value={m.system.load_test ? `${(m.system.load_test.p95_ms / 1000).toFixed(2)} s` : "Not run"}
          status={m.system.load_test ? (m.system.load_test.passed ? "green" : "red") : "na"}
          sub={m.system.load_test ? `p95 with ${m.system.load_test.users} requests at once, ${hourLabel(m.system.load_test.hour)}` : "Run it from Admin console, Data"} />
      </div>

      <Section title="Clinical use">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Stat label="Flags shown per day" value={m.clinical.flags_per_day === null ? "n/a" : m.clinical.flags_per_day.toFixed(1)} sub={`${m.clinical.shown} scores shown to staff`} />
          <Stat label="Alert volume" value={pctPoints(m.clinical.alert_volume_pct)} status={m.clinical.alert_volume_status}
            sub={`Expected ${m.clinical.expected_range[0].toFixed(0)}% to ${m.clinical.expected_range[1].toFixed(0)}% from the held-out test set`} />
          <Stat label="Override rate" value={pctPoints(m.clinical.override_rate)} status={m.clinical.override_status}
            sub={m.clinical.override_change_points === null ? `${m.clinical.reviews} reviews` : `Change ${signed(m.clinical.override_change_points, 1)} pts on the previous 30 days`} />
          <Stat label="Agreement with scores" value={pctPoints(m.clinical.agreement_rate)} status={m.clinical.agreement_status} sub={m.clinical.over_reliance_rule} />
          <Stat label="Flags reviewed" value={pctPoints(m.clinical.review_coverage_pct)} sub="Every flag is reviewed by a clinician" />
          <Stat label="Follow-up completion" value={pctPoints(m.clinical.follow_up_completion_pct)} sub="Follow-ups arranged more than 48 hours ago" />
          <Stat label="Median time to review" value={m.clinical.median_hours_to_review === null ? "n/a" : `${m.clinical.median_hours_to_review.toFixed(0)} h`} sub="From score to decision" />
          <Stat label="Disagree reasons" value={Object.values(m.clinical.disagree_reasons).reduce((a: number, b) => a + (b as number), 0) as number}
            sub={Object.entries(m.clinical.disagree_reasons).map(([k, v]) => `${k}: ${v}`).join(". ") || "None yet"} />
        </div>
      </Section>
    </div>
  );
}
