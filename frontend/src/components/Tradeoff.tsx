import { LineChart } from "./charts";
import { Stat, pct, pctPoints } from "./ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type W = any;

/** Recall, precision and share flagged across decision weights, on the held-out test set. */
export function TradeoffChart({ curve, weight, current, targets }: { curve: W[]; weight: number; current: number; targets: W }) {
  return (
    <LineChart xLabel="Decision weight for early readmission" yMax={1} yFormat={(v) => `${Math.round(v * 100)}%`} current={weight}
      series={[
        { key: "recall", label: "Recall", color: "#1f6b55", points: curve.map((p) => ({ x: p.weight, y: p.recall_lt30 })) },
        { key: "precision", label: "Precision", color: "#c0583f", points: curve.map((p) => ({ x: p.weight, y: p.precision_lt30 })) },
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
      <Stat label="Recall, early readmission" value={pct(d.held_out.recall_lt30)} sub={d.live ? `Arrived outcomes: ${pct(d.live.recall_lt30)} (n ${d.live.n})` : "Held-out test set"} />
      <Stat label="Precision, early readmission" value={pct(d.held_out.precision_lt30)} sub={d.live ? `Arrived outcomes: ${pct(d.live.precision_lt30)}` : "Held-out test set"} />
      <Stat label="Share flagged" value={pctPoints(d.held_out.pct_flagged)} sub={d.live ? `Arrived outcomes: ${pctPoints(d.live.pct_flagged)}` : "Held-out test set"} />
    </div>
  );
}
