import { ArrowDown, ArrowLeft, ArrowUp, CheckCircle2 } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ShapBars } from "../components/charts";
import { ConcernButton } from "../components/Concern";
import { ModeBadge } from "../components/Layout";
import { BandBadge, ErrorText, Loading, Note, Section, Tip, hourLabel, useAction, useApi } from "../components/ui";

interface Patient {
  id: number; name: string; mrn: string; discharge_hour: number; visible: boolean; scored: boolean;
  unit: { name: string; site: string; mode: string; pause_reason: string | null };
  groups: { group: string; fields: { field: string; label: string; value: string; unseen: boolean }[] }[];
  advisory: string; flag_note: string; score_tooltip: string; silent_text: string; reasons_note: string;
  can_review: boolean; band?: string; band_text?: string; score?: number; model_version?: string;
  settings_version?: number; scored_hour?: number; latency_ms?: number;
  reasons?: { text: string; direction: "up" | "down" }[];
  shap?: { field: string; label: string; value: string; shap: number }[];
  review?: { id: number; decision: string; follow_up_type: string | null; disagree_reason: string | null; note: string | null;
    by: string; role: string; simulated: boolean; hour: number; follow_up_done_hour: number | null };
  options: { follow_up_types: string[]; disagree_reasons: string[] };
}

const DECISIONS = [
  { key: "follow_up", label: "Arrange follow-up" },
  { key: "no_follow_up", label: "No extra follow-up" },
  { key: "disagree", label: "Disagree with score" },
];

function ReviewForm({ p }: { p: Patient }) {
  const act = useAction();
  const [decision, setDecision] = useState("");
  const [fu, setFu] = useState("");
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const needsNote = decision === "disagree" && reason === "Other";
  const ready = decision === "no_follow_up" || (decision === "follow_up" && fu) || (decision === "disagree" && reason && (!needsNote || note.trim()));
  return (
    <form className="space-y-3" onSubmit={(e) => {
      e.preventDefault();
      act.mutate({ path: `/api/patients/${p.id}/review`, body: { decision, follow_up_type: fu || null, disagree_reason: reason || null, note: note || null } });
    }}>
      <div className="grid gap-2 sm:grid-cols-3">
        {DECISIONS.map((d) => (
          <label key={d.key} className={`flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-sm ${decision === d.key ? "border-brand-500 bg-brand-50" : "border-slate-200"}`}>
            <input type="radio" name="decision" value={d.key} checked={decision === d.key} onChange={() => setDecision(d.key)} />{d.label}
          </label>
        ))}
      </div>
      {decision === "follow_up" && (
        <div><label className="label">Follow-up type</label>
          <select className="input" value={fu} onChange={(e) => setFu(e.target.value)}>
            <option value="">Choose</option>{p.options.follow_up_types.map((t) => <option key={t}>{t}</option>)}
          </select></div>
      )}
      {decision === "disagree" && (
        <div><label className="label">Reason for disagreeing (required)</label>
          <select className="input" value={reason} onChange={(e) => setReason(e.target.value)}>
            <option value="">Choose a reason</option>{p.options.disagree_reasons.map((t) => <option key={t}>{t}</option>)}
          </select></div>
      )}
      <div><label className="label">Note {needsNote ? "(required for Other)" : "(optional)"}</label>
        <textarea className="input" rows={2} value={note} onChange={(e) => setNote(e.target.value)} /></div>
      <ErrorText error={act.error} />
      <button className="btn-primary" disabled={!ready || act.isPending}>Save decision</button>
    </form>
  );
}

export default function PatientPage() {
  const { id } = useParams();
  const { data: p, isLoading, error } = useApi<Patient>(["patient", id], `/api/patients/${id}`);
  const done = useAction();
  if (isLoading) return <Loading />;
  if (error || !p) return <Note tone="danger">{String(error)}</Note>;
  const DEC: Record<string, string> = { follow_up: "Follow-up arranged", no_follow_up: "No extra follow-up", disagree: "Disagreed with score" };
  return (
    <div className="max-w-6xl space-y-4">
      <div className="flex items-center justify-between">
        <Link to="/worklist" className="inline-flex items-center gap-1 text-sm text-brand-700 hover:underline"><ArrowLeft className="h-4 w-4" />Back to worklist</Link>
        <ConcernButton encounterId={p.id} label="Report a concern about this patient" />
      </div>
      <div className="card flex flex-wrap items-center gap-6 p-5">
        <div>
          <div className="text-lg font-semibold">{p.name}</div>
          <div className="font-mono text-xs text-slate-500">{p.mrn}</div>
        </div>
        <div className="text-sm text-slate-600">{p.unit.site}, {p.unit.name} <ModeBadge mode={p.unit.mode} /></div>
        <div className="text-sm text-slate-600">Discharged {hourLabel(p.discharge_hour)}</div>
        {p.visible && (
          <div className="ml-auto flex items-center gap-4">
            <div className="text-right">
              <div className="text-xs uppercase tracking-wide text-slate-500">Risk band</div>
              <BandBadge band={p.band ?? null} />
            </div>
            <div className="text-right">
              <div className="flex items-center justify-end gap-1 text-xs uppercase tracking-wide text-slate-500">Relative score <Tip text={p.score_tooltip} /></div>
              <div className="text-2xl font-semibold tabular-nums">{p.score}<span className="text-sm text-slate-400"> / 100</span></div>
            </div>
          </div>
        )}
      </div>

      {!p.visible && (
        <Note tone={p.unit.mode === "paused" ? "warn" : "info"}>
          {p.unit.mode === "paused" ? `Score display paused. Reason: ${p.unit.pause_reason}.` : p.silent_text} Normal discharge care applies.
        </Note>
      )}

      {p.visible && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Section title="Why this score">
            <p className="mb-2 text-sm font-medium">{p.band_text}</p>
            <ul className="mb-3 space-y-1.5">
              {p.reasons?.map((r, i) => (
                <li key={i} className="flex items-start gap-2 text-sm">
                  {r.direction === "up" ? <ArrowUp className="mt-0.5 h-4 w-4 text-red-600" aria-label="raises" /> : <ArrowDown className="mt-0.5 h-4 w-4 text-sky-600" aria-label="lowers" />}
                  {r.text}
                </li>
              ))}
            </ul>
            <p className="text-xs text-slate-500">{p.reasons_note}</p>
            <div className="mt-3 border-t border-slate-100 pt-3 text-xs text-slate-500">
              Model {p.model_version}, settings v{p.settings_version}, scored {hourLabel(p.scored_hour)} in {(p.latency_ms ?? 0).toFixed(0)} ms.
              <div className="mt-1 font-medium text-slate-700">{p.advisory}</div>
            </div>
          </Section>
          <Section title="Top 10 factors (SHAP, model log-odds units)">
            <ShapBars rows={p.shap ?? []} />
          </Section>
        </div>
      )}

      {p.visible && (
        <Section title="Review and decision">
          {p.review ? (
            <div className="space-y-2 text-sm">
              <div className="flex items-center gap-2 font-medium"><CheckCircle2 className="h-4 w-4 text-emerald-600" />{DEC[p.review.decision]}
                {p.review.follow_up_type && <span className="font-normal">: {p.review.follow_up_type}</span>}
                {p.review.disagree_reason && <span className="font-normal">: {p.review.disagree_reason}</span>}</div>
              {p.review.note && <p className="text-slate-600">{p.review.note}</p>}
              <p className="text-xs text-slate-500">By {p.review.by}{p.review.simulated ? " (simulated)" : ""}, {hourLabel(p.review.hour)}</p>
              {p.review.decision === "follow_up" && (p.review.follow_up_done_hour !== null
                ? <p className="text-xs text-emerald-700">Follow-up completed {hourLabel(p.review.follow_up_done_hour)}</p>
                : p.can_review && !p.review.simulated && <button className="btn-secondary" onClick={() => done.mutate({ path: `/api/reviews/${p.review!.id}/follow-up-done` })}>Mark follow-up done</button>)}
            </div>
          ) : p.can_review ? <ReviewForm p={p} /> : <p className="text-sm text-slate-500">Not reviewed yet. Your role can view this screen but cannot record a clinical decision.</p>}
        </Section>
      )}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {p.groups.map((g) => (
          <Section key={g.group} title={g.group}>
            <dl className="space-y-1 text-sm">
              {g.fields.map((f) => (
                <div key={f.field} className="flex justify-between gap-3">
                  <dt className="text-slate-500">{f.label}</dt>
                  <dd className="text-right font-medium text-slate-800">{f.value}{f.unseen && <span className="ml-1 text-xs text-amber-700">(new value)</span>}</dd>
                </div>
              ))}
            </dl>
          </Section>
        ))}
      </div>
    </div>
  );
}
