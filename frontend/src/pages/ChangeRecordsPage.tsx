import { Check } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../auth";
import { GatePanel } from "../components/Gate";
import { ErrorText, Loading, Note, PageHeader, Section, hourLabel, useAction, useApi } from "../components/ui";

/* eslint-disable @typescript-eslint/no-explicit-any */
type C = any;

const STEPS = [
  { key: "raised", label: "Raised", who: "Data scientist", field: "raised_by", hour: "raised_hour" },
  { key: "reviewed", label: "Reviewed", who: "Clinical lead, for the Model Risk Committee", field: "reviewed_by", hour: "reviewed_hour" },
  { key: "approved", label: "Approved", who: "PM / sponsor, for the steering committee", field: "approved_by", hour: "approved_hour" },
];
const ORDER = ["draft", "raised", "reviewed", "approved"];

function Record({ cr }: { cr: C }) {
  const act = useAction();
  const [comment, setComment] = useState("");
  const reached = ORDER.indexOf(cr.status);
  const buttons = (["raise", "review", "approve", "reject"] as const).filter((a) => cr.can[a]);
  return (
    <div className="space-y-4">
      <Section title={<span>{cr.code}: {cr.title} <span className="ml-2 rounded bg-slate-100 px-1.5 py-0.5 text-xs font-medium capitalize text-slate-700">{cr.status}</span></span>}>
        <p className="text-sm text-slate-700">{cr.summary}</p>
        <ol className="mt-4 grid gap-2 sm:grid-cols-3">
          {STEPS.map((s, i) => {
            const done = reached >= i + 1 && cr.status !== "rejected";
            return (
              <li key={s.key} className={`rounded-md border p-3 text-sm ${done ? "border-emerald-300 bg-emerald-50" : "border-slate-200"}`}>
                <div className="flex items-center gap-1.5 font-medium">{done && <Check className="h-4 w-4 text-emerald-600" />}{s.label}</div>
                <div className="text-xs text-slate-500">{s.who}</div>
                {done && <div className="mt-1 text-xs">{cr[s.field]}, {hourLabel(cr[s.hour])}</div>}
              </li>
            );
          })}
        </ol>
        {cr.status === "rejected" && <Note tone="warn">Rejected. The data scientist can raise it again after changes.</Note>}
        {buttons.length > 0 && (
          <div className="mt-4 flex flex-wrap items-end gap-2">
            <input className="input max-w-md" placeholder="Comment (required to reject)" value={comment} onChange={(e) => setComment(e.target.value)} />
            {buttons.map((a) => (
              <button key={a} className={a === "reject" ? "btn-danger" : "btn-primary"}
                onClick={() => act.mutate({ path: `/api/change-records/${cr.id}/${a}`, body: { comment: comment || null } }, { onSuccess: () => setComment("") })}>
                {a === "raise" ? "Raise for review" : a === "review" ? "Mark reviewed" : a === "approve" ? "Approve" : "Reject"}
              </button>
            ))}
          </div>
        )}
        <ErrorText error={act.error} />
        <p className="mt-3 text-xs text-slate-500">Nobody can review or approve a record they raised. The system administrator cannot approve change records. Review date: {cr.review_date}.</p>
      </Section>

      <Section title="What changes">
        <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr><th className="th">Measure</th><th className="th">Original target</th><th className="th">Revised target</th></tr></thead>
          <tbody className="divide-y divide-slate-100">{cr.measures.map((m: C) => (
            <tr key={m.key}><td className="td font-medium">{m.measure}</td><td className="td">{m.original}</td><td className="td">{m.revised}</td></tr>
          ))}</tbody>
        </table>
        </div>
      </Section>
      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Justification">
          <ol className="list-decimal space-y-1.5 pl-5 text-sm text-slate-700">{cr.reasons.map((r: string, i: number) => <li key={i}>{r}</li>)}</ol>
        </Section>
        <Section title="Safeguards that come with it">
          <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-700">{cr.safeguards.map((r: string, i: number) => <li key={i}>{r}</li>)}</ul>
          <p className="mt-3 text-xs text-slate-500">Evidence: {cr.evidence}</p>
        </Section>
      </div>
      {cr.comments.length > 0 && (
        <Section title="Comments">
          <ul className="space-y-1 text-sm">{cr.comments.map((c: C, i: number) => <li key={i}><span className="text-xs text-slate-500">{hourLabel(c.hour)}, {c.by} ({c.action}):</span> {c.text}</li>)}</ul>
        </Section>
      )}
    </div>
  );
}

export default function ChangeRecordsPage() {
  const { can } = useAuth();
  const { data, isLoading } = useApi<C[]>(["change-records"], "/api/change-records", 4000);
  const gate = useApi<C>(["gate"], can("registry.view", "cr.view") ? "/api/gate" : null, 4000);
  if (isLoading || !data) return <Loading />;
  return (
    <div className="max-w-6xl space-y-5">
      <PageHeader title="Target change records" subtitle="The project targets change only through an approved change record. The original targets are never deleted or hidden." />
      {data.map((cr) => <Record key={cr.id} cr={cr} />)}
      {gate.data && <Section title="Validation gate, judged again with the current records"><GatePanel gate={gate.data} /></Section>}
    </div>
  );
}
