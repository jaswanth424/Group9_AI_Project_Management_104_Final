import { AlertOctagon, PauseCircle, PlayCircle } from "lucide-react";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../auth";
import { ModeBadge } from "../components/Layout";
import { Empty, ErrorText, Loading, Modal, Note, PageHeader, Section, Tabs, hourLabel, useAction, useApi } from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type A = any;

const SEV: Record<string, string> = {
  Critical: "bg-red-600 text-white", High: "bg-red-100 text-red-800", Medium: "bg-amber-100 text-amber-800", Low: "bg-slate-100 text-slate-700",
};
const Sev = ({ s }: { s: string | null }) => s ? <span className={`rounded px-1.5 py-0.5 text-xs font-semibold ${SEV[s]}`}>{s}</span> : null;

function UnitControls({ units, canPause }: { units: A[]; canPause: boolean }) {
  const act = useAction();
  const [target, setTarget] = useState<{ unit: A; resume: boolean } | null>(null);
  const [reason, setReason] = useState("");
  return (
    <Section title="Score display by unit">
      <div className="divide-y divide-slate-100">
        {units.map((u) => (
          <div key={u.id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
            <div className="min-w-56"><span className="font-medium">{u.site}</span>, {u.name}</div>
            <ModeBadge mode={u.mode} />
            {u.mode === "paused" && <span className="text-xs text-amber-800">Paused {hourLabel(u.paused_at_hour)}: {u.pause_reason}</span>}
            {canPause && (u.mode === "paused"
              ? <button className="btn-secondary ml-auto" onClick={() => setTarget({ unit: u, resume: true })}><PlayCircle className="h-4 w-4" />Resume</button>
              : <button className="btn-danger ml-auto" onClick={() => setTarget({ unit: u, resume: false })}><PauseCircle className="h-4 w-4" />Pause scores</button>)}
          </div>
        ))}
      </div>
      {target && (
        <Modal title={`${target.resume ? "Resume" : "Pause"} score display: ${target.unit.name}`} onClose={() => { setTarget(null); act.reset(); }}>
          <form className="space-y-3" onSubmit={(e) => {
            e.preventDefault();
            act.mutate({ path: `/api/units/${target.unit.id}/${target.resume ? "resume" : "pause"}`, body: { reason } },
              { onSuccess: () => { setTarget(null); setReason(""); } });
          }}>
            <p className="text-sm text-slate-600">{target.resume ? "Scores will show again in the unit's previous mode." : "Scores are hidden from staff at once. Normal discharge care continues. The pause and its reason go in the audit log."}</p>
            <div><label className="label">Reason (required)</label><input className="input" value={reason} onChange={(e) => setReason(e.target.value)} /></div>
            <ErrorText error={act.error} />
            <button className={target.resume ? "btn-primary" : "btn-danger"} disabled={reason.trim().length < 3}>{target.resume ? "Resume" : "Pause now"}</button>
          </form>
        </Modal>
      )}
    </Section>
  );
}

function IncidentRow({ i, canManage }: { i: A; canManage: boolean }) {
  const act = useAction();
  const [note, setNote] = useState("");
  const [open, setOpen] = useState(false);
  return (
    <div className={`rounded-md border p-3 ${i.status !== "resolved" && i.severity === "Critical" ? "border-red-300 bg-red-50/40" : "border-slate-200"}`}>
      <div className="flex flex-wrap items-center gap-2">
        <Sev s={i.severity} />
        <span className="font-medium">{i.title}</span>
        <span className="text-xs text-slate-500">#{i.id}, {i.site}, opened {hourLabel(i.opened_hour)}, owner {i.owner_role === "sys_admin" ? "system administrator" : i.owner_role.replace("_", " ")}</span>
        <span className="ml-auto text-xs font-medium capitalize">{i.status}</span>
      </div>
      {i.description && <p className="mt-1 text-sm text-slate-600">{i.description}</p>}
      <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-600">
        <span>Respond by {hourLabel(i.due_hour)}</span>
        {i.responded_hour !== null ? <span className={i.met_response_time ? "text-emerald-700" : "text-red-700"}>Responded {hourLabel(i.responded_hour)} ({i.met_response_time ? "on time" : "late"})</span>
          : i.overdue ? <span className="font-semibold text-red-700">Response overdue</span> : <span>Open {i.hours_open} h</span>}
        {i.pause_required && (i.paused_hour !== null
          ? <span className={i.pause_within_hour ? "text-emerald-700" : "text-red-700"}>Display paused {hourLabel(i.paused_hour)} ({i.pause_within_hour ? "within 1 hour" : "later than 1 hour"})</span>
          : <span className="inline-flex items-center gap-1 font-semibold text-red-700"><AlertOctagon className="h-3.5 w-3.5" />Pause the score display within 1 hour</span>)}
      </div>
      <p className="mt-1 text-xs text-slate-500">{i.response_rule}</p>
      {i.notes.length > 0 && <ul className="mt-2 space-y-0.5 text-xs text-slate-600">{i.notes.map((n: A, k: number) => <li key={k}>{hourLabel(n.hour)}, {n.by}: {n.text}</li>)}</ul>}
      {canManage && i.status !== "resolved" && (
        open ? (
          <div className="mt-2 flex flex-wrap items-end gap-2">
            <input className="input max-w-md" placeholder="Note or action taken" value={note} onChange={(e) => setNote(e.target.value)} />
            {["respond", "note", "resolve"].map((a) => (
              <button key={a} className={a === "resolve" ? "btn-primary" : "btn-secondary"} disabled={note.trim().length < 2}
                onClick={() => act.mutate({ path: `/api/incidents/${i.id}/${a}`, body: { text: note } }, { onSuccess: () => setNote("") })}>
                {a === "respond" ? "Record response" : a === "note" ? "Add note" : "Resolve"}</button>
            ))}
            <ErrorText error={act.error} />
          </div>
        ) : <button className="mt-2 text-xs font-medium text-brand-700 hover:underline" onClick={() => setOpen(true)}>Update</button>
      )}
    </div>
  );
}

function Concerns() {
  const { can } = useAuth();
  const { data } = useApi<A[]>(["concerns"], "/api/concerns", 4000);
  const act = useAction();
  const [answer, setAnswer] = useState<Record<number, string>>({});
  if (!data) return <Loading />;
  if (!data.length) return <Empty>No concerns reported yet.</Empty>;
  const triage = can("concerns.triage");
  return (
    <div className="space-y-2">
      {data.map((c) => (
        <div key={c.id} className="rounded-md border border-slate-200 p-3 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">{c.category_label}</span><Sev s={c.severity ?? c.suggested_severity} />
            {!c.severity && <span className="text-xs text-slate-500">(suggested)</span>}
            <span className="text-xs text-slate-500">#{c.id} by {c.reported_by}, {c.site}, {hourLabel(c.created_hour)}</span>
            <span className="ml-auto text-xs font-medium capitalize">{c.status}</span>
          </div>
          <p className="mt-1 text-slate-700">{c.description}</p>
          <div className="mt-1 flex flex-wrap gap-4 text-xs">
            <span className={c.triage_overdue ? "font-semibold text-red-700" : c.triage_met === false ? "text-red-700" : "text-slate-600"}>
              Triage {c.triaged_hour !== null ? `done ${hourLabel(c.triaged_hour)}` : `due ${hourLabel(c.triage_due_hour)}`}</span>
            <span className={c.answer_overdue ? "font-semibold text-red-700" : "text-slate-600"}>
              Answer {c.answered_hour !== null ? `sent ${hourLabel(c.answered_hour)}` : `due ${hourLabel(c.answer_due_hour)}`}</span>
            {c.incident_id && <span>Incident #{c.incident_id}</span>}
          </div>
          {c.response && <p className="mt-1 text-xs text-slate-600">Response: {c.response}</p>}
          {triage && c.status !== "answered" && (
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {c.status === "open" ? (
                <>
                  <span className="text-xs text-slate-500">Confirm severity:</span>
                  {["Critical", "High", "Medium", "Low"].map((s) => (
                    <button key={s} className="btn-secondary" onClick={() => act.mutate({ path: `/api/concerns/${c.id}/triage`, body: { severity: s } })}>{s}</button>
                  ))}
                </>
              ) : (
                <>
                  <input className="input max-w-md" placeholder="Answer to the reporter" value={answer[c.id] ?? ""}
                    onChange={(e) => setAnswer({ ...answer, [c.id]: e.target.value })} />
                  <button className="btn-primary" disabled={(answer[c.id] ?? "").trim().length < 3}
                    onClick={() => act.mutate({ path: `/api/concerns/${c.id}/answer`, body: { response: answer[c.id] } })}>Send answer</button>
                </>
              )}
            </div>
          )}
        </div>
      ))}
      <ErrorText error={act.error} />
    </div>
  );
}

function NewIncident({ onClose, units }: { onClose: () => void; units: A[] }) {
  const act = useAction();
  const sites = [...new Map(units.map((u: A) => [u.site_id, u.site])).entries()];
  const [site, setSite] = useState(String(sites[0]?.[0] ?? ""));
  const [sev, setSev] = useState("Medium");
  const [title, setTitle] = useState("");
  const [desc, setDesc] = useState("");
  return (
    <Modal title="Log an incident" onClose={onClose}>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: "/api/incidents", body: { severity: sev, title, description: desc, site_id: site ? Number(site) : null } }, { onSuccess: onClose }); }}>
        <div><label className="label">Site</label><select className="input" value={site} onChange={(e) => setSite(e.target.value)}>
          {sites.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
          <option value="">All sites</option>
        </select></div>
        <div><label className="label">Severity</label><select className="input" value={sev} onChange={(e) => setSev(e.target.value)}>{["Critical", "High", "Medium", "Low"].map((s) => <option key={s}>{s}</option>)}</select></div>
        <div><label className="label">Title</label><input className="input" value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div><label className="label">Description</label><textarea className="input" rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} /></div>
        <ErrorText error={act.error} />
        <button className="btn-primary" disabled={title.trim().length < 3}>Log incident</button>
      </form>
    </Modal>
  );
}

export default function IncidentsPage() {
  const { data, isLoading } = useApi<A>(["incidents"], "/api/incidents", 3000);
  const [params] = useSearchParams();
  const [tab, setTab] = useState<"incidents" | "concerns">(params.get("tab") === "concerns" ? "concerns" : "incidents");
  const [adding, setAdding] = useState(false);
  if (isLoading || !data) return <Loading />;
  const open = data.incidents.filter((i: A) => i.status !== "resolved");
  const critical = open.filter((i: A) => i.pause_required && i.paused_hour === null);
  return (
    <div className="space-y-4">
      <PageHeader title="Incidents and concerns" subtitle={`As of ${hourLabel(data.hour)}. Concerns are triaged within 1 business day.`}
        actions={data.can_manage && <button className="btn-secondary" onClick={() => setAdding(true)}>Log an incident</button>} />
      {critical.length > 0 && <Note tone="danger">{critical.length} Critical incident{critical.length > 1 ? "s need" : " needs"} the score display paused within 1 hour of opening.</Note>}
      <UnitControls units={data.units} canPause={data.can_pause} />
      <Tabs tabs={[{ key: "incidents", label: `Incidents (${open.length} open)` }, { key: "concerns", label: "Concerns" }]} value={tab} onChange={setTab} />
      {tab === "incidents" ? (data.incidents.length ? <div className="space-y-2">{data.incidents.map((i: A) => <IncidentRow key={i.id} i={i} canManage={data.can_manage} />)}</div>
        : <Empty>No incidents recorded.</Empty>) : <Concerns />}
      {adding && <NewIncident onClose={() => setAdding(false)} units={data.units} />}
    </div>
  );
}
