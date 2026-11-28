import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FastForward, Pause, Play, RotateCcw } from "lucide-react";
import { useState } from "react";
import { api, simClock, type SimState, type SiteSummary } from "../api";
import { useAuth } from "../auth";
import { ModeBadge } from "../components/Layout";
import { Faults, LoadTest, SimSettings, StartingPoints } from "../components/SimTools";

const SPEEDS = [
  { value: 1, label: "1 hour/s" },
  { value: 6, label: "6 hours/s" },
  { value: 24, label: "1 day/s" },
  { value: 72, label: "3 days/s" },
];

export default function SimulationPage() {
  const { can } = useAuth();
  const control = can("sim.control");
  const qc = useQueryClient();
  const summary = useQuery({
    queryKey: ["sim-summary"],
    queryFn: () => api<{ state: SimState; sites: SiteSummary[] }>("/api/sim/summary"),
    refetchInterval: 1500,
  });
  const [day, setDay] = useState("");
  const [seed, setSeed] = useState("");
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
    <div className="max-w-6xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Simulation</h1>
        <p className="text-sm text-slate-500">
          Each simulated day, every active unit discharges patients drawn from the held-out test set. Each patient is
          scored at discharge, and the true outcome arrives 30 simulated days later.
        </p>
      </div>

      {state && (
        <div className="card flex flex-wrap items-end gap-6 p-5">
          <div>
            <div className="label">Clock</div>
            <div className="text-2xl font-semibold tabular-nums">{simClock(state)}</div>
            <div className="text-xs text-slate-500">
              Project week {state.week}, run {state.run_number}, seed {state.seed}
            </div>
          </div>
          {control && (
            <>
              <div className="flex gap-2">
                {state.playing ? (
                  <button className="btn-secondary" onClick={() => act.mutate({ path: "/api/sim/pause" })}>
                    <Pause className="h-4 w-4" aria-hidden /> Pause
                  </button>
                ) : (
                  <button className="btn-primary" onClick={() => act.mutate({ path: "/api/sim/play" })}>
                    <Play className="h-4 w-4" aria-hidden /> Play
                  </button>
                )}
              </div>
              <div>
                <label className="label" htmlFor="speed">Speed</label>
                <select id="speed" className="input w-36" value={state.speed}
                  onChange={(e) => act.mutate({ path: "/api/sim/speed", body: { hours_per_second: Number(e.target.value) } })}>
                  {SPEEDS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                </select>
              </div>
              <form className="flex items-end gap-2" onSubmit={(e) => {
                e.preventDefault();
                act.mutate({ path: "/api/sim/jump", body: { day: Number(day) } });
              }}>
                <div>
                  <label className="label" htmlFor="jump">Jump to day</label>
                  <input id="jump" className="input w-24" type="number" min={state.day + 1} value={day}
                    onChange={(e) => setDay(e.target.value)} />
                </div>
                <button className="btn-secondary" disabled={!day || act.isPending}>
                  <FastForward className="h-4 w-4" aria-hidden /> Jump
                </button>
              </form>
              <form className="ml-auto flex items-end gap-2" onSubmit={(e) => {
                e.preventDefault();
                if (window.confirm("Reset clears all simulated patients, scores, reviews and outcomes. Users, settings and the audit log are kept. Continue?")) {
                  act.mutate({ path: "/api/sim/reset", body: seed ? { seed: Number(seed) } : {} });
                }
              }}>
                <div>
                  <label className="label" htmlFor="seed">Seed</label>
                  <input id="seed" className="input w-24" type="number" placeholder={String(state.seed)} value={seed}
                    onChange={(e) => setSeed(e.target.value)} />
                </div>
                <button className="btn-danger">
                  <RotateCcw className="h-4 w-4" aria-hidden /> Reset
                </button>
              </form>
            </>
          )}
        </div>
      )}
      {act.isPending && <p className="text-sm text-slate-500">Working</p>}
      {error && <p className="text-sm text-red-700">{error}</p>}

      <div className="card overflow-x-auto">
        <table className="w-full">
          <thead className="border-b border-slate-200 bg-slate-50">
            <tr>
              <th className="th">Site</th>
              <th className="th">Unit</th>
              <th className="th">Mode</th>
              <th className="th">Feed</th>
              <th className="th text-right">Discharges</th>
              <th className="th text-right">Scored</th>
              <th className="th text-right">Shown to staff</th>
              <th className="th text-right">Outcomes arrived</th>
              <th className="th text-right">Rows left</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {sites.map((s) => (
              <tr key={s.site_id}>
                <td className="td">
                  <div className="font-medium">{s.site}</div>
                  <div className="text-xs text-slate-500">{[s.region, s.country].filter(Boolean).join(", ")}, phase {s.phase}</div>
                </td>
                <td className="td">{s.unit}</td>
                <td className="td"><ModeBadge mode={s.mode} /></td>
                <td className="td">{s.feed_active ? "On" : "Off"}</td>
                <td className="td text-right tabular-nums">{s.discharges.toLocaleString()}</td>
                <td className="td text-right tabular-nums">{s.scored.toLocaleString()}</td>
                <td className="td text-right tabular-nums">{s.shown.toLocaleString()}</td>
                <td className="td text-right tabular-nums">{s.outcomes.toLocaleString()}</td>
                <td className="td text-right tabular-nums">{s.rows_left.toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {control && (
        <>
          <StartingPoints />
          <SimSettings />
          <Faults />
          <LoadTest />
        </>
      )}
    </div>
  );
}
