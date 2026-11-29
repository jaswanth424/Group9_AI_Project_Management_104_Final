import { MessageSquareWarning } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../auth";
import { ErrorText, Modal, Note, useAction } from "./ui";

const CATEGORIES = [
  { key: "safety", label: "Patient safety", hint: "Suggested severity: Critical. The score display must be paused within 1 hour." },
  { key: "privacy", label: "Privacy", hint: "Suggested severity: Critical. Report suspected privacy breaches within 1 hour." },
  { key: "data_error", label: "Data error", hint: "Suggested severity: High." },
  { key: "usability", label: "Usability", hint: "Suggested severity: Low." },
  { key: "other", label: "Other", hint: "Suggested severity: Medium." },
];

/** Report a concern (brief module D). Available on every screen to every role. */
export function ConcernButton({ encounterId, label = "Report a concern", compact }: { encounterId?: number; label?: string; compact?: boolean }) {
  const { can } = useAuth();
  const [open, setOpen] = useState(false);
  const [category, setCategory] = useState("usability");
  const [text, setText] = useState("");
  const act = useAction<unknown, { message: string; incident_id: number | null }>();
  if (!can("concern.report")) return null;
  const close = () => { setOpen(false); act.reset(); setText(""); };
  return (
    <>
      <button className={compact ? "btn-secondary px-2.5 py-1.5 text-xs" : "btn-secondary"} onClick={() => setOpen(true)} title={label}>
        <MessageSquareWarning className="h-4 w-4 text-risk-mod" aria-hidden /><span className={compact ? "hidden sm:inline" : ""}>{label}</span>
      </button>
      {open && (
        <Modal title="Report a concern" onClose={close}>
          {act.data ? (
            <div className="space-y-3">
              <Note tone={act.data.incident_id ? "warn" : "ok"}>{act.data.message}</Note>
              <button className="btn-primary" onClick={close}>Close</button>
            </div>
          ) : (
            <form className="space-y-3" onSubmit={(e) => {
              e.preventDefault();
              act.mutate({ path: "/api/concerns", body: { category, description: text, encounter_id: encounterId ?? null } });
            }}>
              <div>
                <label className="label">Category</label>
                <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
                  {CATEGORIES.map((c) => <option key={c.key} value={c.key}>{c.label}</option>)}
                </select>
                <p className="mt-1 text-xs text-slate-500">{CATEGORIES.find((c) => c.key === category)?.hint}</p>
              </div>
              <div>
                <label className="label">What happened?</label>
                <textarea className="input" rows={4} value={text} onChange={(e) => setText(e.target.value)} minLength={5} required />
              </div>
              {encounterId && <p className="text-xs text-slate-500">This concern will be linked to the patient you are viewing.</p>}
              <ErrorText error={act.error} />
              <button className="btn-primary" disabled={text.trim().length < 5 || act.isPending}>Send</button>
            </form>
          )}
        </Modal>
      )}
    </>
  );
}
