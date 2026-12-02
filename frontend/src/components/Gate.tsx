import { CheckCircle2, MinusCircle, XCircle } from "lucide-react";
import { fmtValue } from "./ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type GateData = any;

function Mark({ v }: { v: boolean | null }) {
  if (v === null) return <MinusCircle className="h-4 w-4 text-slate-300" aria-label="not a condition" />;
  return v ? <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-label="met" /> : <XCircle className="h-4 w-4 text-red-600" aria-label="not met" />;
}

/** Validation gate: both target sets side by side, judged on the full held-out test set. */
export function GatePanel({ gate }: { gate: GateData }) {
  // A pass on the revised targets only is amber: the original targets are still not met
  const box = gate.result === "fail" ? "border-red-300 bg-red-50 text-red-800"
    : gate.result === "pass_revised" ? "border-amber-300 bg-amber-50 text-amber-900"
    : "border-emerald-300 bg-emerald-50 text-emerald-800";
  return (
    <div className="space-y-3">
      <div className={`rounded-md border px-4 py-3 ${box}`}>
        <div className="text-base font-semibold">{gate.headline}</div>
        <div className="mt-0.5 text-xs text-slate-600">Judged on the full held-out test set ({gate.n.toLocaleString()} encounters) at weight {gate.weight}.{gate.note ? ` ${gate.note}` : ""}</div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead><tr className="border-b border-slate-100">
            <th className="th">Measure</th><th className="th text-right">Result</th>
            <th className="th">Original target</th><th className="th" /><th className="th">Revised target (CR-001)</th><th className="th" />
          </tr></thead>
          <tbody className="divide-y divide-slate-100">
            {gate.measures.map((m: GateData) => (
              <tr key={m.key}>
                <td className="td font-medium">{m.measure}{m.note && <div className="text-xs font-normal text-slate-500">{m.note}</div>}</td>
                <td className="td text-right tabular-nums">{m.value === null ? "n/a" : fmtValue(m.value, m.format)}</td>
                <td className="td text-xs">{m.original}</td><td className="td"><Mark v={m.met_original} /></td>
                <td className="td text-xs">{m.revised}</td><td className="td"><Mark v={m.met_revised} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {gate.is_standin && <p className="mt-2 text-xs text-slate-500">Results from the current model build. The validated model gives recall 0.489, AUC 0.66 and 29.1% flagged.</p>}
    </div>
  );
}
