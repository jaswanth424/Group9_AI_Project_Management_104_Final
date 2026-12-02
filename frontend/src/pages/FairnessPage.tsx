import { useState } from "react";
import { useAuth } from "../auth";
import { Empty, Loading, Note, PageHeader, Section, SiteSelect, Stat, StatusPill, WindowToggle, num, pct, signed, useApi } from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type F = any;

export default function FairnessPage() {
  const { me } = useAuth();
  const [siteId, setSiteId] = useState<number | null>(me?.site_id ?? 1);
  const [win, setWin] = useState("cumulative");
  const q = new URLSearchParams({ window: win });
  if (siteId) q.set("site_id", String(siteId));
  const { data: f, isLoading } = useApi<F>(["fairness", siteId, win], `/api/fairness?${q}`, 5000);
  if (isLoading || !f) return <Loading />;
  return (
    <div className="space-y-6">
      <PageHeader title="Fairness"
        subtitle={<>How well the model catches early readmissions (recall), and how often it flags patients, by age band, sex and race. Arrived outcomes only. {f.site}.</>}
        actions={<>{!me?.site_id && <SiteSelect value={siteId} onChange={setSiteId} allowAll />}<WindowToggle value={win} onChange={setWin} /></>} />
      <Note>{f.rule} Groups with fewer than {f.min_group_size} early readmissions are marked too small to judge, not hidden. Race is shown as recorded. The fairness rules were not loosened by CR-001.</Note>
      {f.n_outcomes === 0 ? <Empty>No outcomes have arrived yet.</Empty> : (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Stat label="Overall recall" value={pct(f.overall.recall)} sub={`${f.overall.positives} early readmissions`} />
            <Stat label="Outcomes" value={f.overall.n.toLocaleString()} sub="Arrived so far in this window" />
            <Stat label="Mean score against observed rate" value={`${num(f.overall.calibration_ratio, 2)}x`} sub="Class weighting inflates the score" />
          </div>
          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 2xl:grid-cols-2">
            {f.groups.map((g: F) => (
              <Section key={g.field} title={g.label} className={g.field === "age" ? "2xl:col-span-2" : ""}>
                <div className="overflow-x-auto"><table className="w-full min-w-[30rem] text-sm">
                  <thead><tr className="border-b border-slate-100">
                    <th className="th pl-0">Group</th><th className="th w-[38%]">Recall against overall</th><th className="th text-right">Gap</th>
                    <th className="th text-right">Flagged</th><th className="th text-right">Calib.</th><th className="th pr-0 text-right">Status</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {g.rows.map((r: F) => {
                      const small = r.status === "too_small";
                      return (
                        <tr key={r.value}>
                          <td className="td pl-0"><div className="whitespace-nowrap font-medium">{r.label ?? r.value}</div><div className="text-xs text-slate-400">{r.positives} of {r.n}</div></td>
                          <td className="td">
                            {small || r.recall === null ? null : (
                              <div className="relative h-2.5 rounded-full bg-slate-100" title={`Recall ${pct(r.recall)}, overall ${pct(f.overall.recall)}`}>
                                <div className={`h-full rounded-full ${r.status === "red" ? "bg-risk-high-bar" : r.status === "amber" ? "bg-risk-mod-bar" : "bg-brand-500"}`} style={{ width: `${Math.min(r.recall, 1) * 100}%` }} />
                                <div className="absolute -top-1 h-[18px] w-0.5 rounded bg-forest" style={{ left: `${f.overall.recall * 100}%` }} aria-hidden />
                              </div>
                            )}
                            {!small && r.recall !== null && <div className="mt-1 text-xs tabular-nums text-slate-500">{pct(r.recall)}</div>}
                          </td>
                          <td className="td text-right tabular-nums">{small || r.gap_points === null ? "" : `${signed(r.gap_points, 1)}`}</td>
                          <td className="td text-right tabular-nums">{pct(r.flag_rate, 0)}</td>
                          <td className="td text-right tabular-nums text-xs text-slate-500">{num(r.calibration_ratio, 2)}</td>
                          <td className="td pr-0 text-right"><StatusPill status={r.status} /></td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table></div>
              </Section>
            ))}
          </div>
          <p className="text-xs text-slate-500">The dark tick marks overall recall. Gap is the group's recall minus overall recall, in points. Flagged is the share of the group's patients given a High band. Calib. is the group's mean relative score divided by its observed early readmission rate. A group far from the overall figure is calibrated differently.</p>
        </>
      )}
    </div>
  );
}
