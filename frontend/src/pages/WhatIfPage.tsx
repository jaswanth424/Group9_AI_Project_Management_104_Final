import { useState } from "react";
import { LineChart } from "../components/charts";
import { Loading, Note, PageHeader, Section, Stat, StatusPill, pct, pctPoints, useApi } from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type W = any;

export function TradeoffChart({ curve, weight, current, targets }: { curve: W[]; weight: number; current: number; targets: W }) {
  return (
    <LineChart xLabel="<30 decision weight" yMax={1} yFormat={(v) => `${Math.round(v * 100)}%`} current={weight}
      series={[
        { key: "recall", label: "<30 recall", color: "#1f6b55", points: curve.map((p) => ({ x: p.weight, y: p.recall_lt30 })) },
        { key: "precision", label: "<30 precision", color: "#c0583f", points: curve.map((p) => ({ x: p.weight, y: p.precision_lt30 })) },
        { key: "flagged", label: "Share flagged", color: "#6a7971", dashed: true, points: curve.map((p) => ({ x: p.weight, y: p.pct_flagged / 100 })) },
      ]}
      refLines={[{ y: 0.8, label: "Original recall target 80%", color: "#b91c1c" },
        ...(targets.set === "revised" ? [{ y: targets.recall_min, label: `Revised recall target ${Math.round(targets.recall_min * 100)}%`, color: "#0f766e" },
          { y: targets.pct_flagged_max / 100, label: `Alert limit ${targets.pct_flagged_max}%`, color: "#4f5d56" }] : [])]}
      markers={[{ x: current, label: `Live ${current}` }]}
    />
  );
}

export function WeightNumbers({ d }: { d: W }) {
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      <Stat label="<30 recall" value={pct(d.held_out.recall_lt30)} sub={d.live ? `Arrived outcomes: ${pct(d.live.recall_lt30)} (n ${d.live.n})` : "Held-out test set"} />
      <Stat label="<30 precision" value={pct(d.held_out.precision_lt30)} sub={d.live ? `Arrived outcomes: ${pct(d.live.precision_lt30)}` : "Held-out test set"} />
      <Stat label="Share flagged" value={pctPoints(d.held_out.pct_flagged)} sub={d.live ? `Arrived outcomes: ${pctPoints(d.live.pct_flagged)}` : "Held-out test set"} />
    </div>
  );
}

export default function WhatIfPage() {
  const [w, setW] = useState(1.15);
  const { data, isLoading } = useApi<W>(["whatif", w], `/api/whatif?weight=${w}`);
  return (
    <div className="max-w-6xl space-y-5">
      <PageHeader title="What-if threshold explorer" subtitle="Move the <30 weight to see how recall, precision and alert volume trade off. Exploration only. Does not change the live model." />
      <Section>
        <div className="flex flex-wrap items-center gap-4">
          <label className="label mb-0" htmlFor="w">{"<"}30 weight</label>
          <input id="w" type="range" min={1} max={2} step={0.05} value={w} onChange={(e) => setW(Number(e.target.value))} className="w-80 accent-brand-600" />
          <span className="w-12 font-mono text-lg font-semibold">{w.toFixed(2)}</span>
          {data && data.within_approved_targets !== null && <StatusPill status={data.within_approved_targets ? "green" : "red"} label={data.within_approved_targets ? "Inside approved targets" : "Outside approved targets"} />}
          {data && <span className="text-xs text-slate-500">Live weight is {data.current_weight}</span>}
        </div>
      </Section>
      {isLoading || !data ? <Loading /> : (
        <>
          <WeightNumbers d={data} />
          <Section title="Trade-off on the held-out test set"><TradeoffChart curve={data.curve} weight={w} current={data.current_weight} targets={data.targets} /></Section>
          <Note tone="warn">Reaching 80% recall needs a weight near 1.95, which flags about 63% of patients at 14% precision in the team's notebook. That is not a workable alert volume.</Note>
          <Section title="Notebook trade-off table (out-of-fold results)">
            <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead><tr><th className="th">Weight</th><th className="th text-right">Recall</th><th className="th text-right">Precision</th><th className="th text-right">Flagged</th></tr></thead>
              <tbody className="divide-y divide-slate-100">{data.notebook_table.map((r: W) => (
                <tr key={r.weight} className={r.weight === 1.15 ? "bg-brand-50 font-medium" : ""}><td className="td">{r.weight.toFixed(2)}{r.weight === 1.15 ? " (chosen)" : ""}</td>
                  <td className="td text-right tabular-nums">{pct(r.recall_lt30)}</td><td className="td text-right tabular-nums">{pct(r.precision_lt30)}</td><td className="td text-right tabular-nums">{pctPoints(r.pct_flagged)}</td></tr>
              ))}</tbody>
            </table>
            </div>
            {data.is_standin && <p className="mt-2 text-xs text-slate-500">The chart above uses the development stand-in. This table is from the team's notebook.</p>}
          </Section>
        </>
      )}
    </div>
  );
}
