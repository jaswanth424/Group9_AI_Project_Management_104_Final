import { ArrowRight, CheckCircle2, Clock, Phone, PhoneCall, TriangleAlert, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { AttemptLine, LogCallDialog, dischargeLabel, type PatientReview } from "../components/PatientSummary";
import {
  Avatar, BandBadge, Empty, ErrorText, Loading, Modal, Note, PageHeader, PriorityText, SiteSelect, Stat, Tabs,
  hourLabel, useAction, useApi,
} from "../components/ui";

interface Item {
  review: PatientReview;
  patient: { id: number; name: string; mrn: string; discharge_hour: number; initials: string; age_years: string; room: string; diagnosis: string };
  band: string; score: number; due_hour: number; overdue: boolean;
}
interface Plan {
  unit: { id: number; name: string; site: string; site_id: number; mode: string };
  hour: number; open: Item[]; closed: Item[]; planned_today: number; capacity: number; slots_left: number;
  can_edit: boolean; assignees: string[]; follow_up_types: string[]; done_7d: number; closed_total: number;
}

type Filter = "all" | "mine" | "late";

function RemoveDialog({ item, onClose }: { item: Item; onClose: () => void }) {
  const act = useAction();
  const [reason, setReason] = useState("");
  useEffect(() => { if (act.isSuccess) onClose(); }, [act.isSuccess, onClose]);
  return (
    <Modal title={`Remove ${item.patient.name} from the plan`} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: `/api/reviews/${item.review.id}/remove-from-plan`, body: { reason } }); }}>
        <p className="text-sm text-slate-600">The clinical review stays as recorded. A call planned today gives its slot back. The removal is written to the audit log.</p>
        <div><label className="label">Reason (required)</label>
          <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} placeholder="For example: family doctor appointment already booked" /></div>
        <ErrorText error={act.error} />
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-danger" disabled={reason.trim().length < 3 || act.isPending}>Remove from plan</button>
        </div>
      </form>
    </Modal>
  );
}

function CallCard({ item, plan }: { item: Item; plan: Plan }) {
  const [removing, setRemoving] = useState(false);
  const [logging, setLogging] = useState(false);
  const r = item.review;
  return (
    <article className={`rounded-2xl border bg-white p-5 ${item.overdue ? "border-[#eedcae]" : "border-slate-200"}`}>
      <div className="flex flex-wrap items-start gap-4">
        <Avatar initials={item.patient.initials} tone="mint" size="lg" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h3 className="text-[17px] font-semibold text-slate-900">{item.patient.name}</h3>
            <BandBadge band={item.band} />
            {item.overdue && <span className="inline-flex items-center gap-1 rounded-md bg-risk-mod-bg px-2 py-0.5 text-xs font-medium text-risk-mod"><Clock className="h-3 w-3" />Past 48 hours</span>}
          </div>
          <p className="mt-1 text-sm text-slate-500">
            {item.patient.mrn}, <PriorityText priority={r.priority} /> priority, {r.follow_up_type}
          </p>
          <p className="mt-0.5 text-sm text-slate-500">
            Assigned to <span className="text-slate-800">{r.assigned_to ?? "not assigned"}</span>. Planned {hourLabel(r.hour)} by {r.simulated ? "a simulated clinician" : r.by}
            {r.decision === "disagree" && ", who disagreed with the score but wanted follow-up"}.
          </p>
          {r.attempts > 0 && <div className="mt-2"><AttemptLine r={r} /></div>}
          {r.note && <p className="mt-3 border-l-2 border-brand-300 pl-3 text-[15px] text-slate-700">{r.note}</p>}
        </div>
        <div className="flex items-center gap-2">
          <Link to={`/worklist?patient=${item.patient.id}`} className="btn-secondary">Review record<ArrowRight className="h-4 w-4" aria-hidden /></Link>
          {plan.can_edit && (
            <>
              <button className="btn-primary" onClick={() => setLogging(true)}>
                <PhoneCall className="h-4 w-4" aria-hidden />Log call
              </button>
              <button className="btn-ghost" onClick={() => setRemoving(true)} aria-label={`Remove ${item.patient.name} from the plan`} title="Remove from plan">
                <X className="h-4 w-4" />
              </button>
            </>
          )}
        </div>
      </div>
      {removing && <RemoveDialog item={item} onClose={() => setRemoving(false)} />}
      {logging && <LogCallDialog review={r} name={item.patient.name} onClose={() => setLogging(false)} />}
    </article>
  );
}

export default function FollowUpsPage() {
  const { me } = useAuth();
  const [siteId, setSiteId] = useState<number | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const q = siteId ? `?site_id=${siteId}` : "";
  const { data, isLoading, error } = useApi<Plan>(["follow-ups", siteId], `/api/follow-ups${q}`, 3000);
  if (isLoading) return <Loading />;
  if (error || !data) return <Note tone="danger">{String(error)}</Note>;
  const overdue = data.open.filter((i) => i.overdue).length;
  const isMine = (i: Item) => !!me && i.review.assigned_to === me.display_name;
  const mineCount = data.open.filter(isMine).length;
  const shown = data.open.filter((i) => filter === "mine" ? isMine(i) : filter === "late" ? i.overdue : true);
  const used = Math.min(data.planned_today, data.capacity);
  return (
    <div className="space-y-6">
      <PageHeader
        title="Follow-up plan"
        subtitle={<>{data.unit.site}, {data.unit.name}. Calls added after clinical review. The reviewing clinician sets the priority.</>}
        actions={!me?.site_id && <SiteSelect value={siteId ?? data.unit.site_id} onChange={setSiteId} />}
      />

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Call slots today" icon={Phone} tone="mint"
          value={<>{data.planned_today}<span className="ml-1.5 text-sm font-normal text-slate-500">of {data.capacity} used</span></>}
          sub={<div className="mt-1 h-1.5 overflow-hidden rounded-full bg-white">
            <div className={`h-full rounded-full ${data.planned_today > data.capacity ? "bg-risk-high-bar" : "bg-brand-500"}`} style={{ width: `${data.capacity ? (used / data.capacity) * 100 : 0}%` }} />
          </div>} />
        <Stat label="Open calls" icon={PhoneCall} value={data.open.length} sub="Sorted by priority, oldest first" />
        <Stat label="Past 48 hours" icon={TriangleAlert} tone={overdue ? "high" : undefined} value={overdue} sub="Calls not made within two days" />
        <Stat label="Done in the last 7 days" icon={CheckCircle2} value={data.done_7d} sub="Patients reached" />
      </div>

      {data.unit.mode !== "live" && data.open.length === 0 && (
        <Note>Calls are planned when a clinician reviews a shown score and chooses to arrange follow-up. This unit is in {data.unit.mode} mode, so no scores are shown yet.</Note>
      )}
      {data.planned_today > data.capacity && (
        <Note tone="warn" icon={TriangleAlert}>{data.planned_today} calls are planned today, above the unit's {data.capacity} slots. Agree with the team which calls can move to tomorrow.</Note>
      )}

      <section className="card p-5 md:p-6">
        <div className="mb-4 flex items-start justify-between gap-3">
          <div>
            <h2 className="text-[18px] font-semibold">Coordinator call list</h2>
            <p className="mt-0.5 text-sm text-slate-500">{data.open.length} open, {data.slots_left} slots left today. Log each call, including ones where nobody answered.</p>
          </div>
          <PhoneCall className="h-5 w-5 text-slate-400" aria-hidden />
        </div>
        <div className="mb-4">
          <Tabs<Filter> value={filter} onChange={setFilter} tabs={[
            { key: "all", label: "All open", count: data.open.length },
            { key: "mine", label: "Assigned to me", count: mineCount },
            { key: "late", label: "Past 48 hours", count: overdue },
          ]} />
        </div>
        <div className="space-y-3">
          {shown.length ? shown.map((i) => <CallCard key={i.review.id} item={i} plan={data} />)
            : <Empty>{data.open.length
              ? (filter === "mine" ? "No open calls are assigned to you." : "No calls are past 48 hours.")
              : "No open calls. When a clinician arranges follow-up on the discharge overview, the call appears here."}</Empty>}
        </div>
      </section>

      {data.closed.length > 0 && (
        <section className="card overflow-hidden">
          <div className="px-5 pb-3 pt-5">
            <h2 className="text-[16px] font-semibold">Done or removed in the last 7 days</h2>
            {data.closed_total > data.closed.length && <p className="mt-0.5 text-sm text-slate-500">The latest {data.closed.length} of {data.closed_total}</p>}
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="border-y border-slate-100 bg-slate-50/70">
                <tr><th className="th pl-5">Patient</th><th className="th">Discharge</th><th className="th">Priority</th><th className="th">Assigned to</th><th className="th">Outcome</th></tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.closed.map((i) => (
                  <tr key={i.review.id}>
                    <td className="td pl-5"><Link to={`/worklist?patient=${i.patient.id}`} className="font-medium text-slate-900 hover:text-brand-700">{i.patient.name}</Link>
                      <div className="text-xs text-slate-500">{i.patient.mrn}</div></td>
                    <td className="td text-slate-600">{dischargeLabel(i.patient.discharge_hour, data.hour)}</td>
                    <td className="td"><PriorityText priority={i.review.priority} /></td>
                    <td className="td text-slate-600">{i.review.assigned_to ?? ""}</td>
                    <td className="td">{i.review.follow_up_done_hour !== null
                      ? <span className="inline-flex items-center gap-1 text-brand-700"><CheckCircle2 className="h-4 w-4" />Done {hourLabel(i.review.follow_up_done_hour)}</span>
                      : <span className="text-slate-600">Removed: {i.review.removed_reason}</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
