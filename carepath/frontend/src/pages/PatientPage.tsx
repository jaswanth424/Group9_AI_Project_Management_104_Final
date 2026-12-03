import { ArrowLeft } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { ShapBars } from "../components/charts";
import { ConcernButton } from "../components/Concern";
import { useStatus } from "../components/Layout";
import { PatientSummaryBody, type Patient } from "../components/PatientSummary";
import { Loading, Note, Section, errorText, hourLabel, useApi } from "../components/ui";

export default function PatientPage() {
  const { id } = useParams();
  const { data: p, isLoading, error } = useApi<Patient>(["patient", id], `/api/patients/${id}`);
  const { data: status } = useStatus();
  if (isLoading) return <Loading />;
  if (error || !p) return <Note tone="danger">{errorText(error)}</Note>;
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to={`/worklist?patient=${p.id}`} className="inline-flex items-center gap-1.5 text-sm font-medium text-brand-700 hover:underline">
          <ArrowLeft className="h-4 w-4" aria-hidden />Back to discharge overview
        </Link>
        <ConcernButton encounterId={p.id} label="Report a concern about this patient" />
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 xl:grid-cols-[440px_minmax(0,1fr)]">
        <section className="card overflow-hidden" aria-label="Patient discharge summary">
          <PatientSummaryBody p={p} nowHour={status?.sim.hour} />
        </section>

        <div className="space-y-6">
          {p.visible && p.shap && (
            <Section title="What moved the score" subtitle="The ten items in the record that moved this patient's score the most. Bars to the right raised it, bars to the left lowered it. They show association, not cause.">
              <ShapBars rows={p.shap} />
              <p className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
                Model {p.model_version}, settings version {p.settings_version}, scored {hourLabel(p.scored_hour)} in {(p.latency_ms ?? 0).toFixed(0)} ms.
              </p>
            </Section>
          )}
          <Section title="Full record" subtitle="Every input the model used. Values the model never saw in training are marked.">
            <div className="grid gap-x-8 gap-y-6 md:grid-cols-2">
              {p.groups.map((g) => (
                <div key={g.group}>
                  <h3 className="mb-2 text-sm font-semibold text-slate-800">{g.group}</h3>
                  <dl className="divide-y divide-slate-100 text-sm">
                    {g.fields.map((f) => (
                      <div key={f.field} className="flex justify-between gap-3 py-1.5">
                        <dt className="text-slate-500">{f.label}</dt>
                        <dd className="text-right text-slate-900">{f.value}{f.unseen && <span className="ml-1.5 rounded bg-risk-mod-bg px-1 text-xs text-risk-mod">new value</span>}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              ))}
            </div>
          </Section>
        </div>
      </div>
    </div>
  );
}
