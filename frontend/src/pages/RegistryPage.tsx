import { GatePanel } from "../components/Gate";
import { Loading, PageHeader, Section, hourLabel, num, pct, useApi } from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type R = any;

export default function RegistryPage() {
  const { data: r, isLoading } = useApi<R>(["registry"], "/api/registry", 5000);
  if (isLoading || !r) return <Loading />;
  const nb = r.notebook_results;
  const ref = r.reference_run;
  const rows = [
    ["<30 recall", nb.recall_lt30, ref.recall_lt30, "pct"], ["<30 precision", nb.precision_lt30, ref.precision_lt30, "pct"],
    ["<30 F1", nb.f1_lt30, ref.f1_lt30, "num"], ["<30 ROC-AUC", nb.auc_lt30, ref.auc_lt30, "num"],
    ["Macro ROC-AUC", nb.macro_auc, ref.macro_auc, "num"], ["Macro F1", nb.macro_f1, ref.macro_f1, "num"],
    ["Balanced accuracy", nb.balanced_accuracy, ref.balanced_accuracy, "num"], ["Accuracy", nb.accuracy, ref.accuracy, "num"],
    ["Share flagged <30", nb.pct_flagged / 100, ref.pct_flagged / 100, "pct"],
  ] as const;
  return (
    <div className="max-w-6xl space-y-5">
      <PageHeader title="Model registry" subtitle={<>Active version <span className="font-mono">{r.model_version}</span>{r.is_standin ? " (development stand-in)" : ""}. {r.algorithm}.</>} />
      <Section title="Validation gate"><GatePanel gate={r.gate} /></Section>
      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Held-out test results">
          <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr><th className="th">Measure</th><th className="th text-right">Team notebook</th><th className="th text-right">This app (reference run)</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{rows.map(([label, a, b, f]) => (
              <tr key={label}><td className="td">{label}</td><td className="td text-right tabular-nums">{f === "pct" ? pct(a) : num(a)}</td><td className="td text-right tabular-nums">{f === "pct" ? pct(b) : num(b)}</td></tr>
            ))}</tbody>
          </table>
          </div>
          <p className="mt-2 text-xs text-slate-500">{nb.source}. The app scores all {ref.n.toLocaleString()} held-out rows at start-up and must match the notebook within 0.005 once the team's model is loaded.</p>
        </Section>
        <Section title="Training and settings">
          <dl className="space-y-1 text-sm">
            <div className="flex justify-between"><dt className="text-slate-500">Training rows</dt><dd>{r.training_summary.train.toLocaleString()}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Held-out test rows</dt><dd>{r.training_summary.test.toLocaleString()} (NO {r.training_summary.test_classes.NO}, {"<"}30 {r.training_summary.test_classes["<30"]}, {">"}30 {r.training_summary.test_classes[">30"]})</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Split</dt><dd className="text-right">{r.training_summary.split}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Inputs</dt><dd>{r.n_raw_fields} fields, {r.n_features} encoded columns</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Decision weights (live)</dt><dd className="font-mono">{r.decision_weights.join(", ")}</dd></div>
            <div className="flex justify-between"><dt className="text-slate-500">Weights in the model file</dt><dd className="font-mono">{r.bundle_weights.join(", ")}</dd></div>
            {Object.entries(r.params).map(([k, v]) => (
              <div key={k} className="flex justify-between"><dt className="font-mono text-xs text-slate-500">{k}</dt><dd className="font-mono text-xs">{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd></div>
            ))}
          </dl>
          <p className="mt-2 text-xs text-slate-500">{r.training_summary.source}</p>
        </Section>
      </div>
      <Section title="Version use by site">
        <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr><th className="th">Site</th><th className="th">Version</th><th className="th">First scored</th><th className="th">Live since</th><th className="th">Mode</th></tr></thead>
          <tbody className="divide-y divide-slate-100">{r.site_usage.map((s: R) => (
            <tr key={s.site}><td className="td">{s.site}</td><td className="td font-mono text-xs">{s.first_scored_hour === null ? "" : s.model_version}</td>
              <td className="td text-xs">{s.first_scored_hour === null ? "Not started" : hourLabel(s.first_scored_hour)}</td>
              <td className="td text-xs">{s.live_since_hour === null || s.live_since_hour === undefined ? "" : hourLabel(s.live_since_hour)}</td><td className="td capitalize">{s.mode}</td></tr>
          ))}</tbody>
        </table>
        </div>
      </Section>
    </div>
  );
}
