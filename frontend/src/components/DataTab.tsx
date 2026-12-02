import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FastForward, Pause, Play, RotateCcw } from "lucide-react";
import { useState } from "react";
import { api, simClock, type SimState, type SiteSummary } from "../api";
import { ModeBadge } from "./Layout";
import { CoveringNurse, SavedPoints, TestTools } from "./SimTools";
import { Section } from "./ui";

const SPEEDS = [
  { value: 1, label: "1 hour per second" },
  { value: 6, label: "6 hours per second" },
  { value: 24, label: "1 day per second" },
  { value: 72, label: "3 days per second" },
];

/** The Admin console's Data tab: the hospital clock, saved points, covering nurse reviews and test tools. */
export default function DataTab() {
  const qc = useQueryClient();
  const summary = useQuery({
    queryKey: ["sim-summary"],
    queryFn: () => api<{ state: SimState; sites: SiteSummary[] }>("/api/sim/summary"),
    refetchInterval: 1500,
  });
  const [day, setDay] = useState("");
  const [error, setError] = useState<string | null>(null);
  const act = useMutation({
    mutationFn: ({ path, body }: { path: string; body?: unknown }) => api(path, { method: "POST", body: body ?? {} }),
    onSuccess: () => {
      setError(null);
      void qc.invalidateQueries();
    },
    onError: (e: Error) => setError(e.message),
  });
  const state = summary.data?.state;
  const sites = summary.data?.sites ?? [];

  return (
    <div className="space-y-6">
      <Section title="Clock" subtitle="Patients go home between 08:00 and 20:00 and are scored at discharge. Outcomes arrive 30 days later.">
        {state && (
          <div className="flex flex-wrap items-end gap-6">
            <div>
              <div className="label">Hospital time</div>
              <div className="text-2xl font-semibold tabular-nums">{simClock(state)}</div>
            </div>
            <div className="flex gap-2">
              {state.playing ? (
                <button className="btn-secondary" onClick={() => act.mutate({ path: "/api/sim/pause" })}>
                  <Pause className="h-4 w-4" aria-hidden />Stop advancing
                </button>
              ) : (
                <button className="btn-primary" onClick={() => act.mutate({ path: "/api/sim/play" })}>
                  <Play className="h-4 w-4" aria-hidden />Advance time
                </button>
              )}
            </div>
            <div>
              <label className="label" htmlFor="speed">Speed</label>
              <select id="speed" className="input w-44" value={state.speed}
                onChange={(e) => act.mutate({ path: "/api/sim/speed", body: { hours_per_second: Number(e.target.value) } })}>
                {SPEEDS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
              </select>
            </div>
            <form className="flex items-end gap-2" onSubmit={(e) => {
              e.preventDefault();
              act.mutate({ path: "/api/sim/jump", body: { day: state.day + Number(day) } });
            }}>
              <div>
                <label className="label" htmlFor="jump">Skip ahead (days)</label>
                <input id="jump" className="input w-24" type="number" min={1} value={day}
                  onChange={(e) => setDay(e.target.value)} />
              </div>
              <button className="btn-secondary" disabled={!day || act.isPending}>
                <FastForward className="h-4 w-4" aria-hidden />Skip
              </button>
            </form>
          </div>
        )}
        {act.isPending && <p className="mt-2 text-sm text-slate-500">Working</p>}
        {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
      </Section>

      <div className="card overflow-x-auto">
        <table className="w-full">
          <thead className="border-b border-slate-200 bg-slate-50">
            <tr>
              <th className="th">Site</th>
              <th className="th">Unit</th>
              <th className="th">Scores</th>
              <th className="th">Discharge feed</th>
              <th className="th text-right">Discharges</th>
              <th className="th text-right">Scored</th>
              <th className="th text-right">Shown to staff</th>
              <th className="th text-right">Outcomes in</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {sites.map((s) => (
              <tr key={s.site_id}>
                <td className="td">
                  <div className="font-medium">{s.site}</div>
                  <div className="text-xs text-slate-500">{[s.region, s.country].filter(Boolean).join(", ")}</div>
                </td>
                <td className="td">{s.unit}</td>
                <td className="td"><ModeBadge mode={s.mode} /></td>
                <td className="td">{s.feed_active ? "On" : "Off"}</td>
                <td className="td text-right tabular-nums">{s.discharges.toLocaleString()}</td>
                <td className="td text-right tabular-nums">{s.scored.toLocaleString()}</td>
                <td className="td text-right tabular-nums">{s.shown.toLocaleString()}</td>
                <td className="td text-right tabular-nums">{s.outcomes.toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <SavedPoints />
      <CoveringNurse />
      <TestTools />

      <Section title="Reset">
        <div className="flex flex-wrap items-center gap-3">
          <p className="flex-1 text-sm text-slate-600">Clears all patients, scores, reviews and outcomes. Users, settings and the audit log are kept.</p>
          <button className="btn-danger" onClick={() => {
            if (window.confirm("Clear all patients, scores, reviews and outcomes? Users, settings and the audit log are kept.")) {
              act.mutate({ path: "/api/sim/reset" });
            }
          }}>
            <RotateCcw className="h-4 w-4" aria-hidden />Reset
          </button>
        </div>
      </Section>
    </div>
  );
}
