import { useState } from "react";
import { useAuth } from "../auth";
import { Empty, Loading, Note, PageHeader, Section, SiteSelect, StatusPill, WindowToggle, num, pct, signed, useApi } from "../components/ui";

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
    <div className="max-w-6xl space-y-5">
      <PageHeader title="Fairness"
        subtitle={<>{"<"}30 recall and calibration by age band, sex and race, from arrived outcomes only. {f.site}.</>}
        actions={<>{!me?.site_id && <SiteSelect value={siteId} onChange={setSiteId} allowAll />}<WindowToggle value={win} onChange={setWin} /></>} />
      <Note>{f.rule} Groups with fewer than {f.min_group_size} early readmissions are marked too small to judge, not hidden. Race is shown as recorded in the source dataset. The fairness rules were not loosened by CR-001.</Note>
      {f.n_outcomes === 0 ? <Empty>No outcomes have arrived yet.</Empty> : (
        <>
          <div className="text-sm text-slate-600">Overall: recall <span className="font-semibold">{pct(f.overall.recall)}</span> from {f.overall.positives} early readmissions among {f.overall.n.toLocaleString()} outcomes.
            Mean relative score is {num(f.overall.calibration_ratio, 2)} times the observed rate.</div>
          <div className="grid gap-4 lg:grid-cols-3">
            {f.groups.map((g: F) => (
              <Section key={g.field} title={g.label}>
                <table className="w-full text-sm">
                  <thead><tr><th className="th">Group</th><th className="th text-right">Recall</th><th className="th text-right">Gap</th><th className="th text-right">Calib.</th><th className="th" /></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {g.rows.map((r: F) => (
                      <tr key={r.value}>
                        <td className="td">{r.value}<div className="text-[11px] text-slate-400">{r.positives} of {r.n}</div></td>
                        <td className="td text-right tabular-nums">{r.status === "too_small" ? "" : pct(r.recall)}</td>
                        <td className="td text-right tabular-nums">{r.status === "too_small" || r.gap_points === null ? "" : `${signed(r.gap_points, 1)}`}</td>
                        <td className="td text-right tabular-nums text-xs text-slate-500">{num(r.calibration_ratio, 2)}</td>
                        <td className="td"><StatusPill status={r.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Section>
            ))}
          </div>
          <p className="text-xs text-slate-500">Gap is the group's recall minus overall recall, in points. Calib. is the group's mean relative score divided by its observed early readmission rate. A group far from the overall figure is calibrated differently.</p>
        </>
      )}
    </div>
  );
}
