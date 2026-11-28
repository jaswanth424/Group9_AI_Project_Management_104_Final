import { Loading, Note, PageHeader, Section, StatusPill, useApi } from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type A = any;

export default function AnalyticsPage() {
  const { data, isLoading } = useApi<A>(["analytics"], "/api/analytics", 8000);
  if (isLoading || !data) return <Loading />;
  const rule = data.traffic_light_rule;
  return (
    <div className="max-w-7xl space-y-5">
      <PageHeader title="Project analytics" subtitle={data.source} />
      {rule && (
        <div className="grid gap-3 md:grid-cols-3">
          {(rule.statuses ?? []).map((r: A) => (
            <div key={r.status} className="card p-3 text-sm">
              <StatusPill status={r.status.toLowerCase()} label={`${r.status}: ${r.meaning}`} />
              <p className="mt-1 text-slate-600">{r.what_happens}</p>
            </div>
          ))}
        </div>
      )}
      <Section title="Approval checkpoints (Lab 9)">
        <ol className="grid gap-2 md:grid-cols-3 xl:grid-cols-6">
          {data.checkpoints.map((c: A) => (
            <li key={c.id} className="rounded-md border border-slate-200 p-3 text-xs">
              <div className="text-sm font-semibold">{c.id}: {c.name}</div>
              <div className="mt-1 text-slate-600">Reviews: {c.reports_reviewed}</div>
              <div className="mt-1 text-slate-500">Decision: {c.decision_supported}</div>
              {c.id === "CP6" && <div className="mt-1 font-medium text-brand-700">Week 25 (Lab 8). Reviews the revised targets in CR-001.</div>}
            </li>
          ))}
        </ol>
        <p className="mt-2 text-xs text-slate-500">Lab 9 does not give planned weeks or a status for each checkpoint, so none are shown.</p>
      </Section>
      {data.areas.map((a: A) => (
        <Section key={a.area} title={`${a.section} ${a.area}`}>
          <p className="mb-2 text-sm text-slate-600">{a.question}</p>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr><th className="th">Measure</th><th className="th">Target or warning sign</th><th className="th">Review</th><th className="th">Owner</th><th className="th">In the simulation</th></tr></thead>
              <tbody className="divide-y divide-slate-100">{a.measures.map((m: A) => (
                <tr key={m.measure} className="align-top">
                  <td className="td font-medium">{m.measure}<div className="text-xs font-normal text-slate-500">{m.what_it_tells_us}</div></td>
                  <td className="td text-xs">{m.target_or_warning}</td><td className="td text-xs">{m.review}</td><td className="td text-xs">{m.owner}</td>
                  <td className="td text-xs">{m.live_value ? <div className="flex flex-col gap-1"><StatusPill status={m.live_status} />{m.live_value}</div> : <span className="text-slate-400">Not measured here</span>}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
          {a.figure2_values && (
            <details className="mt-2 text-xs text-slate-500">
              <summary className="cursor-pointer">Lab 9 Figure 2 values (planning estimates, not achieved results)</summary>
              <ul className="mt-1 list-disc pl-5">{a.figure2_values.values.map((v: string) => <li key={v}>{v}</li>)}</ul>
            </details>
          )}
        </Section>
      ))}
      <Note>{data.planning_note} Live values come from this simulation where the app can measure them, and they use the approved targets.</Note>
    </div>
  );
}
