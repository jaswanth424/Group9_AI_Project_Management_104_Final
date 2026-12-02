import { Gauge, PlayCircle, Zap } from "lucide-react";
import { useState } from "react";
import { ErrorText, Loading, Note, ReasonDialog, ReasonField, Section, hourLabel, useAction, useApi } from "./ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type A = any;

export function SavedPoints() {
  const { data } = useApi<A[]>(["scenarios"], "/api/sim/scenarios");
  const act = useAction<unknown, A>();
  const [busy, setBusy] = useState<string | null>(null);
  if (!data) return <Loading />;
  return (
    <Section title="Saved points">
      <p className="mb-3 text-sm text-slate-600">Each one clears the current data, then replays the steps up to that date through the same rules the screens use. Nothing in the audit log is removed.</p>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {data.map((s) => (
          <div key={s.key} className="flex flex-col rounded-md border border-slate-200 p-3">
            <div className="text-sm font-semibold">{s.title}</div>
            <p className="mt-1 flex-1 text-xs text-slate-600">{s.detail}</p>
            <button className="btn-primary mt-3 self-start" disabled={act.isPending}
              onClick={() => {
                if (!window.confirm(`Load "${s.title}"? This clears the current data.`)) return;
                setBusy(s.key);
                act.mutate({ path: `/api/sim/scenarios/${s.key}` }, { onSettled: () => setBusy(null) });
              }}>
              <PlayCircle className="h-4 w-4" />{busy === s.key ? "Loading, please wait" : "Load"}
            </button>
          </div>
        ))}
      </div>
      <ErrorText error={act.error} />
      {act.data && <p className="mt-2 text-sm text-emerald-700">Loaded: {act.data.loaded.title}.</p>}
    </Section>
  );
}

export function CoveringNurse() {
  const { data } = useApi<A>(["admin-settings"], "/api/admin/settings");
  const act = useAction();
  const [perDay, setPerDay] = useState<string | null>(null);
  const [agree, setAgree] = useState<string | null>(null);
  const [delay, setDelay] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [asking, setAsking] = useState(false);
  if (!data) return null;
  const s = data.data.simulation;
  const ar = s.auto_reviewer;
  return (
    <Section title="Covering nurse reviews" subtitle="Nurses on the other shifts review patients the day shift has not reached.">
      {asking && <ReasonDialog title={`Turn covering nurse reviews ${ar.enabled ? "off" : "on"}`}
        detail={ar.enabled ? "Only the day shift will review discharges." : "Covering nurses will review patients the day shift has not reached."}
        confirm={`Turn ${ar.enabled ? "off" : "on"}`} error={act.error} busy={act.isPending} onClose={() => setAsking(false)}
        onConfirm={(why) => act.mutate({ path: "/api/admin/simulation", body: { auto_reviewer_enabled: !ar.enabled, reason: why } }, { onSuccess: () => setAsking(false) })} />}
      <form className="space-y-3" onSubmit={(e) => {
        e.preventDefault();
        act.mutate({ path: "/api/admin/simulation", body: {
          discharges_per_unit_per_day: perDay !== null ? Number(perDay) : null,
          agree_rate: agree !== null ? Number(agree) / 100 : null, delay_hours: delay !== null ? Number(delay) : null, reason,
        } }, { onSuccess: () => { setPerDay(null); setAgree(null); setDelay(null); setReason(""); } });
      }}>
        <div className="flex flex-wrap items-end gap-4">
          <div><label className="label">Discharges per unit per day</label><input className="input w-28" type="number" min={1} max={60} value={perDay ?? s.discharges_per_unit_per_day} onChange={(e) => setPerDay(e.target.value)} /></div>
          <div><label className="label">Agrees with the score (%)</label><input className="input w-28" type="number" min={0} max={100} value={agree ?? Math.round(ar.agree_rate * 100)} onChange={(e) => setAgree(e.target.value)} /></div>
          <div><label className="label">Review delay (hours)</label><input className="input w-28" type="number" min={1} max={72} value={delay ?? ar.delay_hours} onChange={(e) => setDelay(e.target.value)} /></div>
          <div className="w-80"><ReasonField value={reason} onChange={setReason} /></div>
          <button className="btn-primary" disabled={(perDay === null && agree === null && delay === null) || reason.trim().length < 3}>Save</button>
        </div>
      </form>
      <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-3 text-sm">
        <span>Covering nurse reviews are <strong>{ar.enabled ? "on" : "off"}</strong>. They review patients whose scores are shown, between 07:00 and 19:00.</span>
        <button className="btn-secondary" onClick={() => { act.reset(); setAsking(true); }}>Turn {ar.enabled ? "off" : "on"}</button>
      </div>
      <ErrorText error={act.error} />
    </Section>
  );
}

export function Faults() {
  const { data } = useApi<A>(["faults"], "/api/sim/faults", 3000);
  const units = useApi<A[]>(["units"], "/api/units");
  const act = useAction();
  const [site, setSite] = useState(2);
  const [kind, setKind] = useState("population_shift");
  const [hours, setHours] = useState("");
  const [rate, setRate] = useState("35");
  const [secs, setSecs] = useState("12");
  if (!data || !units.data) return <Loading />;
  return (
    <Section title="Site faults" subtitle="Start a fault at a site to check that monitoring and incidents pick it up.">
      <form className="flex flex-wrap items-end gap-3" onSubmit={(e) => {
        e.preventDefault();
        act.mutate({ path: "/api/sim/faults", body: { site_id: site, kind, hours: hours ? Number(hours) : null,
          rate: kind === "missing_rise" ? Number(rate) / 100 : null, seconds: kind === "slow_scoring" ? Number(secs) : null } });
      }}>
        <div><label className="label">Site</label><select className="input w-60" value={site} onChange={(e) => setSite(Number(e.target.value))}>{units.data.map((u) => <option key={u.site_id} value={u.site_id}>{u.site}</option>)}</select></div>
        <div><label className="label">Fault</label><select className="input w-64" value={kind} onChange={(e) => setKind(e.target.value)}>{Object.keys(data.kinds).map((k) => <option key={k} value={k}>{String(data.kinds[k]).split(":")[0]}</option>)}</select></div>
        <div><label className="label">Lasts (hours, blank = until ended)</label><input className="input w-28" type="number" min={1} value={hours} onChange={(e) => setHours(e.target.value)} /></div>
        {kind === "missing_rise" && <div><label className="label">Fields missing (%)</label><input className="input w-24" type="number" min={5} max={90} value={rate} onChange={(e) => setRate(e.target.value)} /></div>}
        {kind === "slow_scoring" && <div><label className="label">Extra seconds per score</label><input className="input w-24" type="number" min={1} max={60} value={secs} onChange={(e) => setSecs(e.target.value)} /></div>}
        <button className="btn-danger"><Zap className="h-4 w-4" />Start fault</button>
      </form>
      <p className="mt-2 text-xs text-slate-500">{data.kinds[kind]}. A site's feed must be on for its discharges to arrive. Start a site's feed on the Units tab of the Admin console.</p>
      <ErrorText error={act.error} />
      {data.faults.length > 0 && (
        <table className="mt-3 w-full text-sm">
          <thead><tr><th className="th">Site</th><th className="th">Fault</th><th className="th">From</th><th className="th">Until</th><th className="th" /></tr></thead>
          <tbody className="divide-y divide-slate-100">{data.faults.map((f: A) => (
            <tr key={f.id}><td className="td">{f.site}</td><td className="td">{f.label}</td><td className="td text-xs">{hourLabel(f.start_hour)}</td>
              <td className="td text-xs">{f.end_hour === null ? "Until ended" : hourLabel(f.end_hour)}</td>
              <td className="td text-right">{f.active ? <button className="btn-secondary" onClick={() => act.mutate({ path: `/api/sim/faults/${f.id}/end` })}>End now</button> : <span className="text-xs text-slate-400">Ended</span>}</td></tr>
          ))}</tbody>
        </table>
      )}
    </Section>
  );
}

export function LoadTest() {
  const act = useAction<unknown, A>();
  return (
    <Section title="Load test">
      <div className="flex flex-wrap items-center gap-3">
        <button className="btn-secondary" disabled={act.isPending} onClick={() => act.mutate({ path: "/api/admin/load-test" })}><Gauge className="h-4 w-4" />{act.isPending ? "Running" : "Send 50 scoring requests at once"}</button>
        {act.data && <Note tone={act.data.passed ? "ok" : "danger"}>95% of {act.data.users} requests finished within {(act.data.p95_ms / 1000).toFixed(2)} s (limit {act.data.limit_ms / 1000} s). Slowest {(act.data.max_ms / 1000).toFixed(2)} s. {act.data.passed ? "Passed." : "Failed."}</Note>}
      </div>
      <p className="mt-2 text-xs text-slate-500">The target is 95% of scores shown within 10 seconds with 50 users at once. Each request scores one patient with explanations. The result also shows on Monitoring.</p>
      <ErrorText error={act.error} />
    </Section>
  );
}

/** Faults and the load test, for checking that monitoring works. */
export function TestTools() {
  return (
    <>
      <Faults />
      <LoadTest />
    </>
  );
}
