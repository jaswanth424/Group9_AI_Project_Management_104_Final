import { fmtValue } from "./ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type ResultsData = any;

/** The model's results on the full held-out test set at one decision weight. */
export function ResultsPanel({ results }: { results: ResultsData }) {
  return (
    <div className="space-y-3">
      <p className="text-sm text-slate-600">On the full held-out test set ({results.n.toLocaleString()} encounters) at weight {results.weight}.</p>
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead><tr className="border-b border-slate-100"><th className="th">Measure</th><th className="th text-right">Result</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {results.measures.map((m: ResultsData) => (
              <tr key={m.key}>
                <td className="td font-medium">{m.measure}{m.note && <div className="text-xs font-normal text-slate-500">{m.note}</div>}</td>
                <td className="td text-right tabular-nums">{m.value === null ? "n/a" : fmtValue(m.value, m.format)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {results.is_standin && <p className="mt-2 text-xs text-slate-500">Results from the current model build. The validated model gives recall 0.489, AUC 0.66 and 29.1% flagged.</p>}
    </div>
  );
}
