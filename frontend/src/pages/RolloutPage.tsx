import { CheckCircle2, Circle, Lock, Radio } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../auth";
import { ModeBadge } from "../components/Layout";
import { ErrorText, Loading, Modal, Note, PageHeader, Section, StatusPill, Tabs, hourLabel, pct, pctPoints, useAction, useApi } from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type S = any;

const RATING_STATUS: Record<string, string> = { Ready: "green", "Needs Improvement": "amber", "Not Ready": "red" };

function SignModal({ item, site, onClose }: { item: S; site: S; onClose: () => void }) {
  const act = useAction();
  const [ev, setEv] = useState(item.evidence_needed);
  return (
    <Modal title={`Sign: ${item.check}, ${site.name}`} onClose={onClose}>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: `/api/rollout/checklist/${item.id}/sign`, body: { evidence: ev } }, { onSuccess: onClose }); }}>
        <p className="text-sm text-slate-600">You sign as the {item.signer}. Evidence on file:</p>
        <textarea className="input" rows={3} value={ev} onChange={(e) => setEv(e.target.value)} />
        <ErrorText error={act.error} />
        <button className="btn-primary" disabled={ev.trim().length < 3}>Sign</button>
      </form>
    </Modal>
  );
}

function SiteCard({ s, canManage, canSim }: { s: S; canManage: boolean; canSim: boolean }) {
  const { me, can } = useAuth();
  const act = useAction();
  const [signing, setSigning] = useState<S | null>(null);
  const [goLive, setGoLive] = useState(false);
  const [reason, setReason] = useState("");
  const m = s.metrics;
  const canSwitch = can("mode.switch") && (!me?.site_id || me.site_id === s.id);
  const change = (body: S) => {
    const why = window.prompt("Reason for this change (required)");
    if (why && why.trim().length >= 3) act.mutate({ path: `/api/rollout/sites/${s.id}`, body: { ...body, reason: why } });
  };
  return (
    <div className="space-y-4">
      <div className="card flex flex-wrap items-center gap-4 p-4">
        <div>
          <div className="text-base font-semibold">{s.name}</div>
          <div className="text-xs text-slate-500">{[s.region, s.country].filter(Boolean).join(", ")}{s.is_pilot ? ", Ontario pilot site" : ""}</div>
        </div>
        <div className="text-sm">Phase {s.phase}</div>
        <div className="flex items-center gap-1.5 text-sm">{s.unit.name} <ModeBadge mode={s.unit.mode} /></div>
        <div className="flex items-center gap-1 text-sm"><Radio className={`h-4 w-4 ${s.unit.feed_active ? "text-emerald-600" : "text-slate-400"}`} />Feed {s.unit.feed_active ? "on" : "off"}</div>
        <div className="ml-auto flex flex-wrap gap-2">
          {canManage && <>
            <select className="input w-32" value={s.phase} onChange={(e) => change({ phase: Number(e.target.value) })} aria-label="Phase">
              {[0, 1, 2, 3, 4].map((p) => <option key={p} value={p}>Phase {p}</option>)}
            </select>
            <button className="btn-secondary" onClick={() => change({ feed_active: !s.unit.feed_active })}>{s.unit.feed_active ? "Stop feed" : "Start silent feed"}</button>
          </>}
          {canSwitch && s.unit.mode === "silent" && (
            <button className={s.checklist_complete ? "btn-primary" : "btn-secondary"} disabled={!s.checklist_complete} onClick={() => setGoLive(true)}
              title={s.checklist_complete ? "" : "Blocked until every check is signed"}>
              {!s.checklist_complete && <Lock className="h-4 w-4" />}Go live
            </button>
          )}
          {canSwitch && s.unit.mode === "live" && <button className="btn-secondary" onClick={() => setGoLive(true)}>Return to silent</button>}
        </div>
      </div>
      <ErrorText error={act.error} />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="card p-3 text-sm"><div className="text-xs uppercase text-slate-500">Recall (since start)</div><div className="flex items-center justify-between"><span className="text-lg font-semibold">{pct(m.recall)}</span><StatusPill status={m.recall_status} /></div><div className="text-xs text-slate-500">{m.n_outcomes} outcomes</div></div>
        <div className="card p-3 text-sm"><div className="text-xs uppercase text-slate-500">Coverage</div><div className="flex items-center justify-between"><span className="text-lg font-semibold">{pctPoints(m.coverage_pct)}</span><StatusPill status={m.coverage_status} /></div><div className="text-xs text-slate-500">{s.coverage.days} days of discharges</div></div>
        <div className="card p-3 text-sm"><div className="text-xs uppercase text-slate-500">Data drift</div><div className="flex items-center justify-between"><span className="text-xs">{m.drift_red.length ? `Red: ${m.drift_red.join(", ")}` : m.drift_amber.length ? `Amber: ${m.drift_amber.join(", ")}` : "No alerts"}</span><StatusPill status={m.drift_status} /></div></div>
        <div className="card p-3 text-sm"><div className="text-xs uppercase text-slate-500">Data quality and feed</div><div className="mt-1 flex gap-2"><StatusPill status={m.data_quality_status} label="Missing data" /><StatusPill status={m.feed_status} label="Feed" /></div></div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Pre-go-live checklist" actions={s.checklist_complete ? <StatusPill status="green" label="Complete" /> : <StatusPill status="amber" label="Go-live blocked" />}>
          <ul className="divide-y divide-slate-100">
            {s.checklist.map((i: S) => (
              <li key={i.id} className="flex items-start gap-3 py-2 text-sm">
                {i.signed ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> : <Circle className="mt-0.5 h-4 w-4 shrink-0 text-slate-300" />}
                <div className="flex-1">
                  <div className="font-medium">{i.check} <span className="font-normal text-slate-500">(signed by the {i.signer})</span></div>
                  <div className="text-xs text-slate-500">{i.signed ? `${i.signed_by}, ${hourLabel(i.signed_hour)}. ${i.evidence}` : i.detail}</div>
                </div>
                {i.can_sign && <button className="btn-primary" onClick={() => setSigning(i)}>Sign</button>}
              </li>
            ))}
          </ul>
        </Section>
        <div className="space-y-4">
          <Section title={<span>Readiness scorecard <span className="ml-1 font-normal text-slate-500">(Lab 10 Section 3.1)</span></span>} actions={<StatusPill status={RATING_STATUS[s.overall_rating]} label={`Overall: ${s.overall_rating}`} />}>
            <table className="w-full text-sm"><tbody className="divide-y divide-slate-100">
              {s.readiness.map((r: S) => (
                <tr key={r.area}><td className="td">{r.area}</td><td className="td text-right">
                  {canManage ? (
                    <select className="input w-44" value={r.rating} onChange={(e) => {
                      const why = window.prompt("Reason for the new rating (required)");
                      if (why && why.trim().length >= 3) act.mutate({ path: `/api/rollout/sites/${s.id}/readiness`, body: { area: r.area, rating: e.target.value, reason: why } });
                    }}>{["Ready", "Needs Improvement", "Not Ready"].map((x) => <option key={x}>{x}</option>)}</select>
                  ) : <StatusPill status={RATING_STATUS[r.rating]} label={r.rating} />}
                </td></tr>
              ))}
            </tbody></table>
          </Section>
          <Section title="Training">
            <div className="text-sm">{s.training.trained} of {s.training.total} pilot users trained ({s.training.pct.toFixed(0)}%). Source: {s.training.source}.</div>
            {s.training.users.length > 0 && <ul className="mt-2 space-y-0.5 text-xs text-slate-600">{s.training.users.map((u: S) => <li key={u.user}>{u.user}: {u.passed ? `passed (quiz ${u.quiz_pct}%, confidence ${u.confidence_pct}%)` : "not yet passed"}</li>)}</ul>}
            {canSim && !s.is_pilot && s.training.trained < s.training.total && (
              <button className="btn-secondary mt-2" onClick={() => act.mutate({ path: `/api/rollout/sites/${s.id}/training`, body: { trained: s.training.total } })}>Simulate training completed</button>
            )}
          </Section>
        </div>
      </div>
      {signing && <SignModal item={signing} site={s} onClose={() => setSigning(null)} />}
      {goLive && (
        <Modal title={s.unit.mode === "live" ? "Return to silent mode" : `Go live: ${s.name}`} onClose={() => setGoLive(false)}>
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: `/api/units/${s.unit.id}/mode`, body: { mode: s.unit.mode === "live" ? "silent" : "live", reason } }, { onSuccess: () => { setGoLive(false); setReason(""); } }); }}>
            <p className="text-sm text-slate-600">{s.unit.mode === "live" ? "Scores will be recorded but hidden from staff." : "Staff on this unit will see the risk band, relative score and reasons for new discharges."}</p>
            <div><label className="label">Reason (required)</label><input className="input" value={reason} onChange={(e) => setReason(e.target.value)} /></div>
            <ErrorText error={act.error} />
            <button className="btn-primary" disabled={reason.trim().length < 3}>Confirm</button>
          </form>
        </Modal>
      )}
    </div>
  );
}

export default function RolloutPage() {
  const { data, isLoading } = useApi<S>(["rollout"], "/api/rollout", 4000);
  const [tab, setTab] = useState("1");
  if (isLoading || !data) return <Loading />;
  const site = data.sites.find((s: S) => String(s.id) === tab) ?? data.sites[0];
  return (
    <div className="max-w-7xl space-y-4">
      <PageHeader title="Global rollout" subtitle={`${data.note} ${data.ratings_note}`} />
      <div className="card overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="bg-slate-50"><tr><th className="th">Site</th><th className="th">Phase</th><th className="th">Mode</th><th className="th">Readiness</th><th className="th">Checklist</th><th className="th text-right">Outcomes</th><th className="th">Recall</th><th className="th">Drift</th><th className="th">Coverage</th></tr></thead>
          <tbody className="divide-y divide-slate-100">{data.sites.map((s: S) => (
            <tr key={s.id} className="cursor-pointer hover:bg-brand-50/50" onClick={() => setTab(String(s.id))}>
              <td className="td font-medium">{s.name}<div className="text-xs font-normal text-slate-500">{s.country}</div></td>
              <td className="td">{s.phase}</td><td className="td"><ModeBadge mode={s.unit.mode} /></td>
              <td className="td"><StatusPill status={RATING_STATUS[s.overall_rating]} label={s.overall_rating} /></td>
              <td className="td text-xs">{s.checklist.filter((i: S) => i.signed).length} of {s.checklist.length} signed</td>
              <td className="td text-right tabular-nums">{s.metrics.n_outcomes}</td>
              <td className="td"><StatusPill status={s.metrics.recall_status} label={pct(s.metrics.recall)} /></td>
              <td className="td"><StatusPill status={s.metrics.drift_status} /></td>
              <td className="td"><StatusPill status={s.metrics.coverage_status} label={pctPoints(s.metrics.coverage_pct)} /></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      <Tabs tabs={data.sites.map((s: S) => ({ key: String(s.id), label: s.name }))} value={String(site.id)} onChange={setTab} />
      <SiteCard s={site} canManage={data.can_manage_sites} canSim={data.can_sim} />
      <Section title="Rollout phases (Lab 10)">
        <ol className="grid gap-2 md:grid-cols-5">{data.phases.map((p: S) => (
          <li key={p.phase} className="rounded-md border border-slate-200 p-3 text-xs">
            <div className="text-sm font-semibold">{p.phase}: {p.name}</div>
            <div className="mt-1 text-slate-600">{p.scope}</div>
            <div className="mt-1 text-slate-500">Before moving on: {p.check_before_moving_on}</div>
          </li>
        ))}</ol>
      </Section>
      {!data.gate.passes && <Note tone="warn">The Model check cannot be signed anywhere while the validation gate fails: {data.gate.headline}</Note>}
    </div>
  );
}
