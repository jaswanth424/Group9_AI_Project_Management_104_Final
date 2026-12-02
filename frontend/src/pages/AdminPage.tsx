import { RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../auth";
import DataTab from "../components/DataTab";
import { GatePanel } from "../components/Gate";
import { ModeBadge } from "../components/Layout";
import { ErrorText, Loading, Note, PageHeader, ReasonDialog, ReasonField, Section, StatusPill, Tabs, hourLabel, useAction, useApi } from "../components/ui";
import { TradeoffChart, WeightNumbers } from "../components/Tradeoff";

/* eslint-disable @typescript-eslint/no-explicit-any */
type A = any;

function Threshold() {
  const [w, setW] = useState<number | null>(null);
  const { data } = useApi<A>(["threshold", w], `/api/admin/threshold${w !== null ? `?weight=${w}` : ""}`);
  const curve = useApi<A>(["whatif-curve"], "/api/whatif?weight=1.15");
  const act = useAction<unknown, A>();
  const [reason, setReason] = useState("");
  const [ref, setRef] = useState("");
  const [rb, setRb] = useState<{ version: number; reason: string } | null>(null);
  useEffect(() => { if (data && w === null) setW(data.current_weight); }, [data, w]);
  if (!data || w === null) return <Loading />;
  const changed = Math.abs(w - data.current_weight) > 1e-9;
  return (
    <div className="space-y-4">
      <Section title="Live decision weight for early readmission (within 30 days)">
        <div className="flex flex-wrap items-center gap-4">
          <input type="range" min={1} max={2} step={0.05} value={w} onChange={(e) => setW(Number(e.target.value))} className="w-80 accent-brand-600" aria-label="Weight" />
          <span className="font-mono text-lg font-semibold">{w.toFixed(2)}</span>
          <span className="text-sm text-slate-500">Live: {data.current_weight}. Team's chosen weight: {data.bundle_weight}.</span>
          {data.within_approved_targets !== null && <StatusPill status={data.within_approved_targets ? "green" : "red"} label={data.within_approved_targets ? "Inside revised targets" : "Outside revised targets"} />}
        </div>
        <div className="mt-4"><WeightNumbers d={data} /></div>
        {curve.data && <div className="mt-4"><TradeoffChart curve={curve.data.curve} weight={w} current={data.current_weight} targets={data.targets} /></div>}
        {changed && (
          <form className="mt-4 grid gap-3 border-t border-slate-100 pt-4 md:grid-cols-[1fr_16rem_auto]" onSubmit={(e) => {
            e.preventDefault();
            act.mutate({ path: "/api/admin/threshold", body: { weight: w, reason, approval_ref: ref || null } }, { onSuccess: () => { setReason(""); setRef(""); } });
          }}>
            <ReasonField value={reason} onChange={setReason} />
            <div><label className="label">Approval reference (optional)</label><input className="input" value={ref} onChange={(e) => setRef(e.target.value)} placeholder="For example MRC-2026-04" /></div>
            <div className="flex items-end"><button className="btn-primary" disabled={reason.trim().length < 3 || act.isPending}>Apply weight {w.toFixed(2)}</button></div>
            {data.within_approved_targets === false && <div className="md:col-span-3"><Note tone="warn">This weight is outside the revised targets. You can still apply it. The affected measures will turn red and the gate will read "Operating outside approved targets" until the weight is brought back.</Note></div>}
          </form>
        )}
        <ErrorText error={act.error} />
        {act.data && <p className="mt-2 text-sm text-emerald-700">Settings v{act.data.version} applied. The new weight applies to discharges scored from now on. Patients already scored keep their band.</p>}
      </Section>
      <Section title="Validation gate at the weight shown"><GatePanel gate={data.gate_at_weight} /></Section>
      <Section title="Change history and rollback">
        <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr><th className="th">Version</th><th className="th">Weight</th><th className="th">Time</th><th className="th">By</th><th className="th">Reason</th><th className="th" /></tr></thead>
          <tbody className="divide-y divide-slate-100">{data.history.map((h: A, i: number) => (
            <tr key={h.version}><td className="td font-mono">v{h.version}</td><td className="td font-mono">{h.weight}</td><td className="td text-xs">{hourLabel(h.hour)}</td>
              <td className="td text-xs">{h.by}</td><td className="td text-xs">{h.reason}{h.approval_ref ? ` (${h.approval_ref})` : ""}</td>
              <td className="td text-right">{i > 0 && <button className="btn-secondary" onClick={() => setRb({ version: h.version, reason: "" })}><RotateCcw className="h-3.5 w-3.5" />Roll back to v{h.version}</button>}</td></tr>
          ))}</tbody>
        </table>
        </div>
        {rb && (
          <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: "/api/admin/settings/rollback", body: rb }, { onSuccess: () => setRb(null) }); }}>
            <div className="w-96"><ReasonField value={rb.reason} onChange={(v) => setRb({ ...rb, reason: v })} label={`Reason for rolling back to v${rb.version}`} /></div>
            <button className="btn-primary" disabled={rb.reason.trim().length < 3}>Roll back</button>
            <button type="button" className="btn-secondary" onClick={() => setRb(null)}>Cancel</button>
          </form>
        )}
      </Section>
    </div>
  );
}

function Rules() {
  const { data } = useApi<A>(["admin-settings"], "/api/admin/settings");
  const act = useAction();
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [reason, setReason] = useState("");
  const [resetReason, setResetReason] = useState("");
  if (!data) return <Loading />;
  const rules = data.data.rules;
  const changes = Object.fromEntries(Object.entries(edits).filter(([k, v]) => v !== "" && Number(v) !== rules[k]).map(([k, v]) => [k, Number(v)]));
  const t = data.data.targets;
  return (
    <div className="space-y-4">
      <Section title="Project targets (read only)">
        <div className="grid gap-3 md:grid-cols-2 text-sm">
          <div className="rounded-md border border-slate-200 p-3"><div className="font-medium">{t.original.label}</div>
            <div className="text-slate-600">ROC-AUC at least {t.original.auc_lt30_min}, recall at least {t.original.recall_lt30_min * 100}%, calibration slope {t.original.calibration_slope_range.join(" to ")}</div></div>
          <div className="rounded-md border border-slate-200 p-3"><div className="font-medium">{t.revised_cr001.label}</div>
            <div className="text-slate-600">ROC-AUC at least {t.revised_cr001.auc_lt30_min}, recall at least {t.revised_cr001.recall_lt30_min * 100}%, at most {t.revised_cr001.pct_flagged_max}% flagged, lift at least {t.revised_cr001.lift_min}. Review at {t.revised_cr001.review_at}.</div></div>
        </div>
        <p className="mt-2 text-xs text-slate-500">The revised targets from change record CR-001 are in force. Neither set can be edited here, so no admin setting can turn a FAIL into a PASS.</p>
      </Section>
      <Section title={`Operating rules (settings v${data.version})`}>
        <div className="grid gap-x-6 gap-y-2 md:grid-cols-2">
          {data.editable_rules.filter((k: string) => k in rules).map((k: string) => (
            <label key={k} className="flex items-center justify-between gap-3 text-sm">
              <span className="text-slate-600">{data.rule_labels?.[k] ?? k}</span>
              <input className="input w-24 text-right" type="number" step="any" value={edits[k] ?? String(rules[k])} onChange={(e) => setEdits({ ...edits, [k]: e.target.value })} />
            </label>
          ))}
        </div>
        <form className="mt-4 flex flex-wrap items-end gap-2 border-t border-slate-100 pt-4" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: "/api/admin/rules", body: { changes, reason } }, { onSuccess: () => { setEdits({}); setReason(""); } }); }}>
          <div className="w-96"><ReasonField value={reason} onChange={setReason} /></div>
          <button className="btn-primary" disabled={!Object.keys(changes).length || reason.trim().length < 3}>Save {Object.keys(changes).length || ""} change{Object.keys(changes).length === 1 ? "" : "s"}</button>
        </form>
        <ErrorText error={act.error} />
      </Section>
      <Section title="Reset to project defaults">
        <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: "/api/admin/settings/reset-defaults", body: { reason: resetReason } }, { onSuccess: () => setResetReason("") }); }}>
          <div className="w-96"><ReasonField value={resetReason} onChange={setResetReason} /></div>
          <button className="btn-danger" disabled={resetReason.trim().length < 3}>Reset all settings to defaults</button>
        </form>
        <p className="mt-2 text-xs text-slate-500">Restores the weight 1.15 and every starting rule. The history is kept.</p>
      </Section>
    </div>
  );
}

interface Ask { title: string; detail: string; confirm: string; path: string; body: Record<string, unknown> }

function Units() {
  const { data } = useApi<A[]>(["units"], "/api/units");
  const act = useAction();
  const [cap, setCap] = useState<Record<number, string>>({});
  const [ask, setAsk] = useState<Ask | null>(null);
  if (!data) return <Loading />;
  const open = (a: Ask) => { act.reset(); setAsk(a); };
  return (
    <Section title="Units">
      {ask && <ReasonDialog title={ask.title} detail={ask.detail} confirm={ask.confirm} error={act.error} busy={act.isPending}
        onClose={() => setAsk(null)}
        onConfirm={(reason) => act.mutate({ path: ask.path, body: { ...ask.body, reason } }, { onSuccess: () => { setAsk(null); setCap({}); } })} />}
      <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead><tr><th className="th">Site</th><th className="th">Unit</th><th className="th">Score display</th><th className="th">Discharge feed</th><th className="th">Daily follow-up capacity</th><th className="th" /></tr></thead>
        <tbody className="divide-y divide-slate-100">{data.map((u) => (
          <tr key={u.id}><td className="td">{u.site}</td><td className="td">{u.name}</td>
            <td className="td whitespace-nowrap">
              <span className="mr-2"><ModeBadge mode={u.mode} /></span>
              {u.mode !== "paused" && (
                <button className="btn-secondary" onClick={() => open(u.mode === "live"
                  ? { title: `Hide scores on ${u.name}`, detail: "Nurses on this unit stop seeing scores. Patients are still scored, so results can be checked.", confirm: "Hide scores", path: `/api/units/${u.id}/mode`, body: { mode: "silent" } }
                  : { title: `Turn scores on for ${u.name}`, detail: "Nurses on this unit will see the risk score and band for each discharge.", confirm: "Turn scores on", path: `/api/units/${u.id}/mode`, body: { mode: "live" } })}>
                  {u.mode === "live" ? "Hide scores" : "Turn scores on"}
                </button>)}
            </td>
            <td className="td whitespace-nowrap">
              <span className="mr-2">{u.feed_active ? "On" : "Off"}</span>
              <button className="btn-secondary" onClick={() => open({ title: `${u.feed_active ? "Stop" : "Start"} the discharge feed for ${u.site}`, detail: u.feed_active ? "No new discharges arrive from this site until the feed is started again." : "Discharges from this site start arriving for scoring.", confirm: u.feed_active ? "Stop feed" : "Start feed", path: `/api/admin/units/${u.id}`, body: { feed_active: !u.feed_active } })}>
                {u.feed_active ? "Stop" : "Start"}
              </button>
            </td>
            <td className="td"><input className="input w-24" type="number" min={0} value={cap[u.id] ?? String(u.follow_up_capacity)} onChange={(e) => setCap({ ...cap, [u.id]: e.target.value })} /></td>
            <td className="td text-right">{cap[u.id] !== undefined && Number(cap[u.id]) !== u.follow_up_capacity && (
              <button className="btn-primary" onClick={() => open({ title: `Change follow-up capacity on ${u.name}`, detail: `From ${u.follow_up_capacity} to ${Number(cap[u.id])} calls a day.`, confirm: "Save", path: `/api/admin/units/${u.id}`, body: { follow_up_capacity: Number(cap[u.id]) } })}>Save</button>)}</td></tr>
        ))}</tbody>
      </table>
      </div>
      <ErrorText error={act.error} />
      <p className="mt-2 text-xs text-slate-500">Turning scores on shows them to the unit's nurses. Pause and resume are on the Incidents page. A site's discharges arrive only while its feed is on. The follow-up capacity is a proposed setting still to be agreed with clinicians.</p>
    </Section>
  );
}

function Clinical() {
  const { data } = useApi<A>(["admin-settings"], "/api/admin/settings");
  const act = useAction();
  const [fu, setFu] = useState<string | null>(null);
  const [dr, setDr] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  if (!data) return <Loading />;
  const c = data.data.clinical;
  const fuText = fu ?? c.follow_up_types.join("\n");
  const drText = dr ?? c.disagree_reasons.join("\n");
  return (
    <Section title="Clinical options">
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: "/api/admin/clinical-options", body: { follow_up_types: fuText.split("\n"), disagree_reasons: drText.split("\n"), reason } }, { onSuccess: () => { setFu(null); setDr(null); setReason(""); } }); }}>
        <div className="grid gap-4 md:grid-cols-2">
          <div><label className="label">Follow-up types, one per line</label><textarea className="input font-mono" rows={6} value={fuText} onChange={(e) => setFu(e.target.value)} /></div>
          <div><label className="label">Disagree reasons, one per line</label><textarea className="input font-mono" rows={6} value={drText} onChange={(e) => setDr(e.target.value)} /><p className="mt-1 text-xs text-slate-500">"Other" is always kept, and needs a note.</p></div>
        </div>
        <div className="flex items-end gap-2"><div className="w-96"><ReasonField value={reason} onChange={setReason} /></div><button className="btn-primary" disabled={(fu === null && dr === null) || reason.trim().length < 3}>Save</button></div>
        <ErrorText error={act.error} />
      </form>
    </Section>
  );
}

function Users() {
  const { data } = useApi<A>(["admin-users"], "/api/admin/users");
  const act = useAction<unknown, A>();
  const [nu, setNu] = useState({ username: "", display_name: "", role: "nurse", site_id: 1 });
  const [ask, setAsk] = useState<Ask | null>(null);
  if (!data) return <Loading />;
  const bound = (r: string) => data.roles.find((x: A) => x.role === r)?.site_bound;
  const roleName = (r: string) => data.roles.find((x: A) => x.role === r)?.label ?? r;
  const siteName = (id: number) => data.sites.find((s: A) => s.id === id)?.name ?? "";
  const open = (a: Ask) => { act.reset(); setAsk(a); };
  return (
    <div className="space-y-4">
      {ask && <ReasonDialog title={ask.title} detail={ask.detail} confirm={ask.confirm} error={act.error} busy={act.isPending}
        onClose={() => setAsk(null)}
        onConfirm={(reason) => act.mutate({ path: ask.path, body: { ...ask.body, reason } }, { onSuccess: () => setAsk(null) })} />}
      <Section title="Users and roles">
        <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr><th className="th">Name</th><th className="th">Role</th><th className="th">Site</th><th className="th">Status</th><th className="th" /></tr></thead>
          <tbody className="divide-y divide-slate-100">{data.users.map((u: A) => (
            <tr key={u.id}>
              <td className="td"><div className="font-medium text-slate-900">{u.display_name}</div><div className="font-mono text-xs text-slate-500">{u.username}</div></td>
              <td className="td"><select className="input w-48" value={u.role} onChange={(e) => open({ title: `Change the role for ${u.display_name}`, detail: `From ${roleName(u.role)} to ${roleName(e.target.value)}. Their access changes the next time a page loads.`, confirm: "Change role", path: `/api/admin/users/${u.id}`, body: { role: e.target.value, site_id: bound(e.target.value) ? (u.site_id ?? 1) : null } })}>
                {data.roles.map((r: A) => <option key={r.role} value={r.role}>{r.label}</option>)}</select></td>
              <td className="td">{bound(u.role) ? (
                <select className="input w-48" value={u.site_id ?? ""} onChange={(e) => open({ title: `Move ${u.display_name} to another site`, detail: `From ${siteName(u.site_id)} to ${siteName(Number(e.target.value))}. They will see only that site's patients.`, confirm: "Change site", path: `/api/admin/users/${u.id}`, body: { site_id: Number(e.target.value) } })}>
                  {data.sites.map((s: A) => <option key={s.id} value={s.id}>{s.name}</option>)}</select>) : <span className="text-xs text-slate-500">All sites</span>}</td>
              <td className="td">{u.active ? <StatusPill status="green" label="Active" /> : <StatusPill status="na" label="Disabled" />}</td>
              <td className="td whitespace-nowrap text-right">
                <button className="btn-secondary mr-1" onClick={() => open({ title: `${u.active ? "Disable" : "Enable"} ${u.display_name}`, detail: u.active ? "They will not be able to sign in. Their past activity stays in the audit log." : "They will be able to sign in again.", confirm: u.active ? "Disable account" : "Enable account", path: `/api/admin/users/${u.id}`, body: { active: !u.active } })}>{u.active ? "Disable" : "Enable"}</button>
                <button className="btn-secondary" onClick={() => act.mutate({ path: `/api/admin/users/${u.id}/reset-password` })}>Reset password</button>
              </td>
            </tr>
          ))}</tbody>
        </table>
        </div>
        <ErrorText error={act.error} />
        {act.data?.message && <p className="mt-2 text-sm text-emerald-700">{act.data.message}</p>}
        <p className="mt-2 text-xs text-slate-500">What each role can do is fixed in this version, so a change here cannot lock everyone out. You cannot disable yourself or change your own role.</p>
      </Section>
      <Section title="Add a user">
        <form className="flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: "/api/admin/users", body: { ...nu, site_id: bound(nu.role) ? nu.site_id : null } }, { onSuccess: () => setNu({ ...nu, username: "", display_name: "" }) }); }}>
          <div><label className="label">Name</label><input className="input w-48" value={nu.display_name} onChange={(e) => setNu({ ...nu, display_name: e.target.value })} /></div>
          <div><label className="label">Username</label><input className="input w-36" value={nu.username} onChange={(e) => setNu({ ...nu, username: e.target.value.toLowerCase() })} /></div>
          <div><label className="label">Role</label><select className="input w-56" value={nu.role} onChange={(e) => setNu({ ...nu, role: e.target.value })}>{data.roles.map((r: A) => <option key={r.role} value={r.role}>{r.label}</option>)}</select></div>
          {bound(nu.role) && <div><label className="label">Site</label><select className="input w-56" value={nu.site_id} onChange={(e) => setNu({ ...nu, site_id: Number(e.target.value) })}>{data.sites.map((s: A) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></div>}
          <button className="btn-primary" disabled={nu.username.length < 3 || nu.display_name.length < 2}>Add user</button>
        </form>
        <p className="mt-2 text-xs text-slate-500">New users get the starting password. Use Reset password if someone is locked out.</p>
      </Section>
    </div>
  );
}

export default function AdminPage() {
  const { can } = useAuth();
  const tabs = [
    can("threshold.change") && { key: "threshold", label: "Decision threshold" },
    can("rules.edit") && { key: "rules", label: "Targets and rules" },
    can("sites.manage") && { key: "units", label: "Units" },
    can("clinical_options.edit") && { key: "clinical", label: "Clinical options" },
    can("users.manage") && { key: "users", label: "Users and roles" },
    can("sim.control") && { key: "data", label: "Data" },
  ].filter(Boolean) as { key: string; label: string }[];
  const [params, setParams] = useSearchParams();
  const asked = params.get("tab");
  const tab = asked && tabs.some((t) => t.key === asked) ? asked : (tabs[0]?.key ?? "threshold");
  const setTab = (key: string) => setParams({ tab: key }, { replace: true });
  return (
    <div className="space-y-4">
      <PageHeader title="Admin console" subtitle="Changes to the model settings make a new numbered settings version with a required reason. Every change on these tabs goes in the audit log." />
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      {tab === "threshold" && <Threshold />}
      {tab === "rules" && <Rules />}
      {tab === "units" && <Units />}
      {tab === "clinical" && <Clinical />}
      {tab === "users" && <Users />}
      {tab === "data" && <DataTab />}
    </div>
  );
}
