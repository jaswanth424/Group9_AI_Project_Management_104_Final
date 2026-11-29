import {
  ArrowDown, ArrowRight, ArrowUp, BedDouble, Check, CheckCircle2, EyeOff, FlaskConical, History, Lock, PauseCircle,
  PhoneCall, PhoneMissed, Pill, ShieldCheck, Siren, TriangleAlert, type LucideIcon,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { Avatar, ErrorText, Loading, Modal, Note, PriorityText, Tip, hourLabel, useAction, useApi } from "./ui";

export interface PatientReview {
  id: number; decision: string; follow_up_type: string | null; disagree_reason: string | null; note: string | null;
  by: string; role: string; simulated: boolean; hour: number; follow_up_done_hour: number | null;
  priority: string | null; assigned_to: string | null; removed_hour: number | null; removed_reason: string | null;
  updated_hour: number | null; on_plan: boolean; attempts: number; last_attempt_hour: number | null;
  last_attempt_outcome: string | null;
}

export interface Patient {
  id: number; name: string; mrn: string; discharge_hour: number; visible: boolean; scored: boolean;
  unit: { id: number; name: string; site: string; mode: string; pause_reason: string | null; follow_up_capacity: number };
  context: { initials: string; age_years: string; sex: string; room: string; attending: string; diagnosis: string;
    destination: string; length_of_stay: string };
  facts: { icon: string; title: string; detail: string }[];
  to_confirm: string[];
  fictional_note: string;
  groups: { group: string; fields: { field: string; label: string; value: string; unseen: boolean }[] }[];
  advisory: string; flag_note: string; score_tooltip: string; silent_text: string; reasons_note: string;
  can_review: boolean; band?: string; band_text?: string; score?: number; model_version?: string;
  settings_version?: number; scored_hour?: number; latency_ms?: number; suggested_priority?: string;
  reasons?: { text: string; direction: "up" | "down" }[];
  shap?: { field: string; label: string; value: string; shap: number }[];
  review?: PatientReview;
  options: { follow_up_types: string[]; disagree_reasons: string[]; priorities: string[]; assignees: string[] };
}

const FACT_ICON: Record<string, LucideIcon> = { history: History, siren: Siren, bed: BedDouble, pill: Pill, flask: FlaskConical };

const RISK_CARD: Record<string, { box: string; word: string; text: string }> = {
  High: { box: "border-[#f1d3c8] bg-risk-high-bg", word: "text-risk-high", text: "Higher risk of readmission within 30 days" },
  Moderate: { box: "border-[#eedcae] bg-risk-mod-bg", word: "text-risk-mod", text: "Readmission possible, but later than 30 days" },
  Low: { box: "border-[#d3e2cb] bg-risk-low-bg", word: "text-risk-low", text: "No readmission predicted" },
};

const DECISIONS = [
  { key: "follow_up", label: "Arrange follow-up" },
  { key: "no_follow_up", label: "No extra follow-up" },
  { key: "disagree", label: "Disagree with score" },
];
const DECISION_TEXT: Record<string, string> = {
  follow_up: "Follow-up arranged", no_follow_up: "No extra follow-up", disagree: "Disagreed with the score",
};
const decisionText = (r: PatientReview) =>
  r.decision === "disagree" && r.on_plan ? "Disagreed with the score, follow-up arranged" : DECISION_TEXT[r.decision];

/* ---------- logging a follow-up call ---------- */

const OUTCOMES = [
  { key: "done", label: "Reached the patient", hint: "The follow-up is done and leaves the plan." },
  { key: "no_answer", label: "No answer", hint: "The call stays open so someone can try again." },
  { key: "left_message", label: "Left a message", hint: "The call stays open until the patient is reached." },
  { key: "wrong_number", label: "Number not working", hint: "The call stays open. Check the contact details." },
];

/** Record what happened on a follow-up call. Only "Reached the patient" closes it. */
export function LogCallDialog({ review, name, onClose }: { review: PatientReview; name: string; onClose: () => void }) {
  const act = useAction();
  // Nothing is chosen at first, so a stray click cannot close a call by mistake
  const [outcome, setOutcome] = useState("");
  useEffect(() => { if (act.isSuccess) onClose(); }, [act.isSuccess, onClose]);
  return (
    <Modal title={`Log the call to ${name}`} onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => {
        e.preventDefault();
        act.mutate(outcome === "done"
          ? { path: `/api/reviews/${review.id}/follow-up-done` }
          : { path: `/api/reviews/${review.id}/attempt`, body: { outcome } });
      }}>
        <p className="text-sm text-slate-600">{review.follow_up_type}{review.attempts > 0 && `. ${review.attempts} earlier ${review.attempts === 1 ? "attempt" : "attempts"}, last one: ${review.last_attempt_outcome?.toLowerCase()}`}.</p>
        <fieldset className="grid gap-1.5">
          <legend className="label">What happened?</legend>
          {OUTCOMES.map((o) => (
            <label key={o.key} className={`flex cursor-pointer items-start gap-2.5 rounded-lg border px-3 py-2 text-sm ${outcome === o.key ? "border-brand-500 bg-mint-soft" : "border-slate-200 hover:border-slate-300"}`}>
              <input type="radio" name="outcome" value={o.key} checked={outcome === o.key} onChange={() => setOutcome(o.key)} className="mt-0.5 accent-brand-700" />
              <span><span className="font-medium text-slate-900">{o.label}</span><span className="block text-xs text-slate-500">{o.hint}</span></span>
            </label>
          ))}
        </fieldset>
        <ErrorText error={act.error} />
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={!outcome || act.isPending}>{outcome === "done" ? "Mark follow-up done" : "Save attempt"}</button>
        </div>
      </form>
    </Modal>
  );
}

export function AttemptLine({ r }: { r: PatientReview }) {
  if (!r.attempts) return null;
  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-700">
      <PhoneMissed className="h-3 w-3" aria-hidden />
      {r.attempts} {r.attempts === 1 ? "attempt" : "attempts"}, last {r.last_attempt_outcome?.toLowerCase()} {hourLabel(r.last_attempt_hour)}
    </span>
  );
}

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-[13px] text-slate-500">{label}</dt>
      <dd className="mt-0.5 truncate text-[15px] text-slate-900">{children}</dd>
    </div>
  );
}

export function dischargeLabel(h: number, nowHour?: number): string {
  const day = Math.floor(h / 24);
  const time = `${String(h % 24).padStart(2, "0")}:00`;
  if (nowHour !== undefined) {
    const today = Math.floor(nowHour / 24);
    if (day === today) return `Today, ${time}`;
    if (day === today - 1) return `Yesterday, ${time}`;
  }
  return `Day ${day}, ${time}`;
}

/* ---------- review form and recorded review ---------- */

function ReviewForm({ p, slotsLeft }: { p: Patient; slotsLeft?: number }) {
  const act = useAction();
  const [decision, setDecision] = useState("");
  const [priority, setPriority] = useState(p.suggested_priority ?? "Standard");
  const [fu, setFu] = useState("");
  const { me } = useAuth();
  const mine = me && p.options.assignees.includes(me.display_name) ? me.display_name : p.options.assignees[0];
  const [assignee, setAssignee] = useState(mine ?? "");
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const [planAnyway, setPlanAnyway] = useState(false);
  const needsNote = decision === "disagree" && reason === "Other";
  // A follow-up is planned when the clinician arranges one, or disagrees and still wants one
  const plan = decision === "follow_up" || (decision === "disagree" && planAnyway);
  const ready = decision !== "" && (!plan || (fu && assignee))
    && (decision !== "disagree" || (reason && (!needsNote || note.trim())));
  return (
    <form className="space-y-4" onSubmit={(e) => {
      e.preventDefault();
      act.mutate({ path: `/api/patients/${p.id}/review`, body: {
        decision, priority: plan ? priority : null, follow_up_type: plan ? fu : null,
        assigned_to: plan ? assignee : null,
        disagree_reason: decision === "disagree" ? reason : null, note: note || null } });
    }}>
      <fieldset>
        <legend className="label">Your decision</legend>
        <div className="grid gap-1.5">
          {DECISIONS.map((d) => (
            <label key={d.key} className={`flex cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2 text-sm transition-colors ${decision === d.key ? "border-brand-500 bg-mint-soft font-medium text-brand-800" : "border-slate-200 hover:border-slate-300"}`}>
              <input type="radio" name={`decision-${p.id}`} value={d.key} checked={decision === d.key} onChange={() => setDecision(d.key)} className="accent-brand-700" />
              {d.label}
            </label>
          ))}
        </div>
      </fieldset>
      {decision === "disagree" && (
        <div className="space-y-3">
          <div>
            <label className="label" htmlFor={`dr-${p.id}`}>Reason for disagreeing (required)</label>
            <select id={`dr-${p.id}`} className="input" value={reason} onChange={(e) => setReason(e.target.value)}>
              <option value="">Choose a reason</option>{p.options.disagree_reasons.map((t) => <option key={t}>{t}</option>)}
            </select>
          </div>
          <label className="flex cursor-pointer items-start gap-2.5 text-sm text-slate-700">
            <input type="checkbox" checked={planAnyway} onChange={(e) => setPlanAnyway(e.target.checked)} className="mt-0.5 accent-brand-700" />
            <span>Arrange follow-up anyway<span className="block text-xs text-slate-500">For example, when the score looks too low for this patient.</span></span>
          </label>
        </div>
      )}
      {plan && (
        <div>
          <label className="label" htmlFor={`prio-${p.id}`}>Clinician-assigned follow-up priority</label>
          <select id={`prio-${p.id}`} className="input" value={priority} onChange={(e) => setPriority(e.target.value)}>
            {p.options.priorities.map((x) => <option key={x}>{x}</option>)}
          </select>
          <p className="mt-1 text-xs text-slate-500">Suggested from the band: {p.suggested_priority}. You decide.</p>
        </div>
      )}
      {plan && (
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="label" htmlFor={`fu-${p.id}`}>Follow-up type</label>
            <select id={`fu-${p.id}`} className="input" value={fu} onChange={(e) => setFu(e.target.value)}>
              <option value="">Choose</option>{p.options.follow_up_types.map((t) => <option key={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className="label" htmlFor={`as-${p.id}`}>Assign the call to</label>
            <select id={`as-${p.id}`} className="input" value={assignee} onChange={(e) => setAssignee(e.target.value)}>
              {p.options.assignees.map((t) => <option key={t}>{t}</option>)}
            </select>
          </div>
          {slotsLeft === 0 && (
            <p className="text-xs text-amber-800 sm:col-span-2">No call slots are left today. The call will still be added, above capacity.</p>
          )}
        </div>
      )}
      <div>
        <label className="label" htmlFor={`note-${p.id}`}>Clinical review note {needsNote ? "(required for Other)" : "(optional)"}</label>
        <textarea id={`note-${p.id}`} className="input" rows={3} value={note} onChange={(e) => setNote(e.target.value)}
          placeholder="For example: confirm home support, transport and medicines." />
      </div>
      <ErrorText error={act.error} />
      <button className="btn-primary w-full py-2.5" disabled={!ready || act.isPending}>
        <Check className="h-4 w-4" aria-hidden />
        {plan ? "Save review and add to follow-up plan" : "Save clinical review"}
      </button>
    </form>
  );
}

function EditReview({ p, r, onClose }: { p: Patient; r: PatientReview; onClose: () => void }) {
  const act = useAction();
  const [priority, setPriority] = useState(r.priority ?? p.suggested_priority ?? "Standard");
  const [fu, setFu] = useState(r.follow_up_type ?? "");
  const [assignee, setAssignee] = useState(r.assigned_to ?? p.options.assignees[0]);
  const [note, setNote] = useState(r.note ?? "");
  useEffect(() => { if (act.isSuccess) onClose(); }, [act.isSuccess, onClose]);
  const isFu = r.on_plan && r.removed_hour === null && r.follow_up_done_hour === null;
  return (
    <Modal title="Update clinical review" onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => {
        e.preventDefault();
        act.mutate({ path: `/api/reviews/${r.id}`, method: "PATCH",
          body: { priority, note, ...(isFu ? { follow_up_type: fu, assigned_to: assignee } : {}) } });
      }}>
        <p className="text-sm text-slate-600">{decisionText(r)}. The decision stays as recorded. Every change is written to the audit log.</p>
        {isFu && (
          <div>
            <label className="label">Clinician-assigned follow-up priority</label>
            <select className="input" value={priority} onChange={(e) => setPriority(e.target.value)}>
              {p.options.priorities.map((x) => <option key={x}>{x}</option>)}
            </select>
          </div>
        )}
        {isFu && (
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="label">Follow-up type</label>
              <select className="input" value={fu} onChange={(e) => setFu(e.target.value)}>
                {p.options.follow_up_types.map((t) => <option key={t}>{t}</option>)}
              </select></div>
            <div><label className="label">Assigned to</label>
              <select className="input" value={assignee} onChange={(e) => setAssignee(e.target.value)}>
                {p.options.assignees.map((t) => <option key={t}>{t}</option>)}
              </select></div>
          </div>
        )}
        <div><label className="label">Clinical review note</label>
          <textarea className="input" rows={3} value={note} onChange={(e) => setNote(e.target.value)} /></div>
        <ErrorText error={act.error} />
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={act.isPending}>Save changes</button>
        </div>
      </form>
    </Modal>
  );
}

function RecordedReview({ p, r, next }: { p: Patient; r: PatientReview; next?: ReactNode }) {
  const [editing, setEditing] = useState(false);
  const [logging, setLogging] = useState(false);
  const onPlan = r.on_plan && r.removed_hour === null;
  return (
    <div className="space-y-3">
      <div className="flex items-center gap-2 text-[15px] font-medium text-slate-900">
        <CheckCircle2 className="h-5 w-5 text-brand-500" aria-hidden />Clinical review recorded
      </div>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 rounded-xl bg-slate-50 p-4 text-sm">
        <div className={r.on_plan ? "" : "col-span-2"}><dt className="text-[13px] text-slate-500">Decision</dt><dd className="mt-0.5 font-medium">{decisionText(r)}</dd></div>
        {r.on_plan && <div><dt className="text-[13px] text-slate-500">Priority</dt><dd className="mt-0.5"><PriorityText priority={r.priority} /></dd></div>}
        {r.follow_up_type && <div><dt className="text-[13px] text-slate-500">Follow-up</dt><dd className="mt-0.5">{r.follow_up_type}</dd></div>}
        {r.assigned_to && <div><dt className="text-[13px] text-slate-500">Call assigned to</dt><dd className="mt-0.5">{r.assigned_to}</dd></div>}
        {r.disagree_reason && <div className="col-span-2"><dt className="text-[13px] text-slate-500">Reason for disagreeing</dt><dd className="mt-0.5">{r.disagree_reason}</dd></div>}
        {r.note && <div className="col-span-2"><dt className="text-[13px] text-slate-500">Note</dt><dd className="mt-0.5 border-l-2 border-brand-200 pl-3 text-slate-700">{r.note}</dd></div>}
      </dl>
      <p className="flex items-center gap-1.5 text-xs text-slate-500">
        <Check className="h-3.5 w-3.5" aria-hidden />Reviewed by {r.by}{r.simulated ? " (simulated)" : ""}, {hourLabel(r.hour)}
        {r.updated_hour !== null && `, updated ${hourLabel(r.updated_hour)}`}
      </p>
      {onPlan && (r.follow_up_done_hour !== null
        ? <Note tone="ok" icon={CheckCircle2}>Follow-up call completed {hourLabel(r.follow_up_done_hour)}.</Note>
        : (
          <div className="space-y-2 rounded-xl border border-brand-100 bg-mint-soft px-3.5 py-3 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <PhoneCall className="h-4 w-4 text-brand-600" aria-hidden />
              <span className="flex-1">On the follow-up plan{r.assigned_to ? `, assigned to ${r.assigned_to}` : ""}.</span>
              <Link to="/follow-ups" className="text-sm font-medium text-brand-700 hover:underline">View plan</Link>
            </div>
            <AttemptLine r={r} />
          </div>
        ))}
      {r.removed_hour !== null && <Note tone="warn">Removed from the follow-up plan {hourLabel(r.removed_hour)}. Reason: {r.removed_reason}</Note>}
      {next}
      {p.can_review && (
        <div className="grid gap-2">
          <button className="btn-secondary" onClick={() => setEditing(true)}>Update clinical review</button>
          {onPlan && r.follow_up_done_hour === null && (
            <button className="btn-secondary" onClick={() => setLogging(true)}>
              <PhoneCall className="h-4 w-4" aria-hidden />Log the call
            </button>
          )}
        </div>
      )}
      {editing && <EditReview p={p} r={r} onClose={() => setEditing(false)} />}
      {logging && <LogCallDialog review={r} name={p.name} onClose={() => setLogging(false)} />}
    </div>
  );
}

/* ---------- the summary itself ---------- */

export function PatientSummaryBody({ p, nowHour, slotsLeft, compact, next }: {
  p: Patient; nowHour?: number; slotsLeft?: number; compact?: boolean; next?: ReactNode;
}) {
  const risk = p.band ? RISK_CARD[p.band] : null;
  return (
    <div className="divide-y divide-slate-100">
      <div className="px-5 pb-5 pt-4">
        <div className="flex items-start gap-3.5">
          <Avatar initials={p.context.initials} tone="mint" size="lg" />
          <div className="min-w-0">
            <h3 className="truncate text-[20px] font-semibold leading-tight text-slate-900">{p.name}</h3>
            <p className="mt-1 text-sm text-slate-500">{p.mrn}, {p.context.age_years} years, {p.context.sex}</p>
          </div>
        </div>
        <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-4">
          <Detail label="Main diagnosis">{p.context.diagnosis}</Detail>
          <Detail label="Room and unit">{p.context.room}, {p.unit.name}</Detail>
          <Detail label="Discharge">{dischargeLabel(p.discharge_hour, nowHour)}</Detail>
          <Detail label="Attending physician">{p.context.attending}</Detail>
          {!compact && <Detail label="Discharge to">{p.context.destination}</Detail>}
          {!compact && <Detail label="Length of stay">{p.context.length_of_stay} days</Detail>}
        </dl>
      </div>

      <div className="space-y-4 px-5 py-5">
        {p.visible && risk ? (
          <div className={`rounded-xl border p-4 ${risk.box}`}>
            <div className="flex items-start justify-between gap-2">
              <span className="text-sm text-slate-700">Relative readmission risk</span>
              <span className="flex items-center gap-1 text-sm tabular-nums text-slate-700">
                Score {p.score}<span className="text-slate-400">/100</span><Tip text={p.score_tooltip} />
              </span>
            </div>
            <div className={`mt-1 text-[30px] font-semibold leading-tight ${risk.word}`}>{p.band}</div>
            <p className="mt-1 text-[13px] leading-relaxed text-slate-600">{risk.text}. This ranks patients for review. It is not a chance of readmission.</p>
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-600">
            <div className="mb-1 flex items-center gap-2 font-medium text-slate-800">
              {p.unit.mode === "paused" ? <PauseCircle className="h-4 w-4 text-amber-700" /> : <EyeOff className="h-4 w-4" />}
              {p.unit.mode === "paused" ? "Score display paused" : !p.scored ? "Not scored" : "Score hidden in the silent pilot"}
            </div>
            {p.unit.mode === "paused" ? `Reason: ${p.unit.pause_reason}. ` : p.scored ? `${p.silent_text} ` : "The data feed did not reach the model for this patient. "}
            Normal discharge care applies.
          </div>
        )}

        {p.visible && p.reasons && (
          <div>
            <div className="mb-2 flex items-baseline justify-between">
              <h4 className="text-[15px] font-semibold">Why the model ranked this patient here</h4>
            </div>
            <ul className="space-y-2">
              {p.reasons.map((r, i) => (
                <li key={i} className="flex items-start gap-2.5 text-sm">
                  <span className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md ${r.direction === "up" ? "bg-risk-high-bg text-risk-high" : "bg-risk-low-bg text-risk-low"}`}>
                    {r.direction === "up" ? <ArrowUp className="h-3.5 w-3.5" aria-label="raises the score" /> : <ArrowDown className="h-3.5 w-3.5" aria-label="lowers the score" />}
                  </span>
                  {r.text}
                </li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-slate-500">{p.reasons_note}</p>
          </div>
        )}

        <div>
          <div className="mb-2.5 flex items-baseline justify-between gap-2">
            <h4 className="text-[15px] font-semibold">Factors for clinical review</h4>
            <span className="text-xs text-slate-400">From the record</span>
          </div>
          <ul className="space-y-3">
            {p.facts.map((f) => {
              const I = FACT_ICON[f.icon] ?? History;
              return (
                <li key={f.title} className="flex gap-3">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-slate-200 text-slate-500"><I className="h-4 w-4" aria-hidden /></span>
                  <div className="leading-snug">
                    <div className="text-[15px] text-slate-900">{f.title}</div>
                    <div className="text-[13px] text-slate-500">{f.detail}</div>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>

        {p.to_confirm.length > 0 && (
          <div className="rounded-xl border border-[#eedcae] bg-[#fcf6e6] px-4 py-3">
            <div className="mb-1 flex items-center gap-2 text-sm font-medium text-risk-mod"><TriangleAlert className="h-4 w-4" aria-hidden />Information to confirm</div>
            <ul className="space-y-0.5 pl-6 text-[13px] text-slate-700">
              {p.to_confirm.map((t) => <li key={t} className="list-disc">{t}</li>)}
            </ul>
          </div>
        )}
      </div>

      {p.visible && (
        <div className="px-5 py-5">
          {p.review ? <RecordedReview p={p} r={p.review} next={next} /> : p.can_review ? (
            <>
              <div className="mb-1 flex items-center gap-2 text-[15px] font-semibold"><ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden />Clinical review</div>
              <p className="mb-4 text-[13px] text-slate-500">Consider the whole patient before you decide on follow-up.</p>
              <ReviewForm key={p.id} p={p} slotsLeft={slotsLeft} />
            </>
          ) : (
            <p className="text-sm text-slate-500">Not reviewed yet. Your role can view this patient but cannot record a clinical decision.</p>
          )}
          <p className="mt-4 text-center text-xs text-slate-500">{p.advisory} The score never replaces a clinical assessment.</p>
        </div>
      )}

      <div className="flex items-center gap-1.5 px-5 py-3 text-xs text-slate-400">
        <Lock className="h-3.5 w-3.5" aria-hidden />{p.fictional_note}
      </div>
    </div>
  );
}

/** The right-hand panel on the discharge overview. */
export function PatientPanel({ id, nowHour, slotsLeft, next, onNext }: {
  id: number; nowHour: number; slotsLeft: number; next?: { id: number; name: string } | null; onNext?: (id: number) => void;
}) {
  const { data: p, isLoading, error } = useApi<Patient>(["patient", String(id)], `/api/patients/${id}`);
  const nextButton = next && onNext ? (
    <button className="btn-primary w-full py-2.5" onClick={() => onNext(next.id)}>
      Next patient to review: {next.name}<ArrowRight className="h-4 w-4" aria-hidden />
    </button>
  ) : p?.review && !next ? (
    <Note tone="ok" icon={CheckCircle2}>No more pending reviews in this list.</Note>
  ) : null;
  return (
    <section className="card overflow-hidden" aria-label="Patient discharge summary">
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
        <h2 className="text-sm font-medium text-slate-600">Patient discharge summary</h2>
        <Link to={`/patients/${id}`} className="text-sm font-medium text-brand-700 hover:underline">Full record</Link>
      </div>
      {isLoading ? <Loading /> : error || !p ? <div className="p-5"><Note tone="danger">{String(error)}</Note></div>
        : <PatientSummaryBody p={p} nowHour={nowHour} slotsLeft={slotsLeft} compact next={onNext ? nextButton : undefined} />}
    </section>
  );
}
