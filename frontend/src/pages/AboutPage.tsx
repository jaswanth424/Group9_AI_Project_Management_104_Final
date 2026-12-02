import type { ReactNode } from "react";
import { BandBadge, PageHeader } from "../components/ui";
import { useStatus } from "../components/Layout";

const RESULTS: [string, string][] = [
  ["Readmitted within 30 days, share caught (recall)", "48.9% (1,127 of 2,305)"],
  ["Flagged patients readmitted within 30 days (precision)", "19.3%"],
  ["Ranking quality for early readmission (ROC-AUC)", "0.66"],
  ["Share of discharges flagged", "29.1%"],
  ["Improvement over flagging at random (lift)", "1.68 times"],
];

const TARGETS: [string, string, string][] = [
  ["Early readmission ROC-AUC", "At least 0.75", "At least 0.65"],
  ["Early readmission recall", "At least 80%", "At least 45%"],
  ["Share of discharges flagged", "To be agreed with clinicians", "At most 30%"],
  ["Lift over chance", "None", "At least 1.5 times"],
  ["Fairness gaps", "Under 5 points, above 10 blocks go-live", "Unchanged"],
];

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="card p-5">
      <h2 className="mb-3 text-[15px] font-semibold text-slate-900">{title}</h2>
      <div className="space-y-2 text-sm leading-relaxed text-slate-700">{children}</div>
    </section>
  );
}

export default function AboutPage() {
  const { data: status } = useStatus();
  const running = status?.model_version;
  return (
    <div className="space-y-5">
      <PageHeader title="About this model"
        subtitle={<>LightGBM with three outcomes: not readmitted, readmitted within 30 days, readmitted after 30 days. The validated model is readmit-lgbm-tier3-v1{running && running !== "readmit-lgbm-tier3-v1" ? `. The build running now is ${running}` : ""}.</>} />

      <div className="grid items-start gap-5 lg:grid-cols-5">
        <div className="space-y-5 lg:col-span-3">
          <Card title="Who it is for">
            <p>Adults with diabetes leaving hospital after an inpatient medical stay. Each patient is scored once, at discharge, from information already in the record.</p>
            <p>It helps the discharge nurse decide who needs extra follow-up, such as a call within 48 hours or a medication review. It is not a diagnosis, and a nurse decides in every case.</p>
          </Card>

          <Card title="What the score means">
            <p>The score runs from 0 to 100 and ranks patients against each other. It is not a percentage chance of readmission. The model was trained with class weights, which push the scores for early readmission upward, so they are not calibrated.</p>
            <p>The model misses about half of early readmissions. A Low band does not mean a patient is safe. Every patient still gets the usual discharge care.</p>
          </Card>

          <Card title="How the risk band is set">
            <p>The band is not a cut on the score. The model gives each patient a likelihood for each of the three outcomes. The likelihood of readmission within 30 days is multiplied by the decision weight (1.15 today), and the band follows whichever outcome comes out largest.</p>
            <dl className="space-y-2 pt-1">
              <div className="flex items-start gap-3"><dt className="w-24 shrink-0"><BandBadge band="High" /></dt><dd>Readmission within 30 days comes out largest.</dd></div>
              <div className="flex items-start gap-3"><dt className="w-24 shrink-0"><BandBadge band="Moderate" /></dt><dd>Readmission after 30 days comes out largest.</dd></div>
              <div className="flex items-start gap-3"><dt className="w-24 shrink-0"><BandBadge band="Low" /></dt><dd>No readmission comes out largest.</dd></div>
            </dl>
            <p>So two patients with the same score can sit in different bands. With a weight of 1.15, no patient scoring under 30 can be High. Above 30, the band depends on the other two outcomes. Raising the weight flags more patients and catches more early readmissions, with more false alarms.</p>
          </Card>

          <Card title="Model limitations">
            <ul className="list-disc space-y-1 pl-5">
              <li>Performance is below the original targets. It misses about half of early readmissions and raises many false alarms.</li>
              <li>It struggles to tell readmission within 30 days from readmission after 30 days.</li>
              <li>Discharge-related inputs, such as discharge destination, must be known at the time of scoring. If they are not, results are overstated.</li>
              <li>The reasons shown come from SHAP. They show association, not cause. Some patterns, such as a respiratory main diagnosis lowering the score, need clinical review.</li>
            </ul>
          </Card>

          <Card title="Data limitations">
            <ul className="list-disc space-y-1 pl-5">
              <li>The data comes from US hospitals between 1999 and 2008, not Ontario. Care, coding (ICD-9, where Canada uses ICD-10-CA) and populations differ.</li>
              <li>Readmissions to other hospitals are not captured. Social factors such as housing, support and income are not in the data.</li>
              <li>Race is recorded inconsistently, and 2.2% is Unknown. Fairness results for small groups are unreliable.</li>
              <li>Some patients have more than one encounter. The split keeps each patient in one set, but in real use earlier stays inform later ones.</li>
            </ul>
          </Card>
        </div>

        <div className="space-y-5 lg:col-span-2">
          <Card title="Results on the held-out test set">
            <p className="text-[13px] text-slate-500">20,075 encounters the model never saw in training.</p>
            <table className="w-full">
              <tbody className="divide-y divide-slate-100">
                {RESULTS.map(([k, v]) => (
                  <tr key={k}><td className="py-2 pr-4">{k}</td><td className="py-2 text-right font-medium tabular-nums">{v}</td></tr>
                ))}
              </tbody>
            </table>
          </Card>

          <Card title="Targets: original and revised (CR-001)">
            <p>The model does not meet the original project targets. The team revised them openly through change record CR-001. The revised targets are provisional and are reviewed at checkpoint CP6 against pilot outcomes.</p>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead><tr className="text-left text-[13px] text-slate-500"><th className="py-1.5 pr-3 font-medium">Measure</th><th className="py-1.5 pr-3 font-medium">Original</th><th className="py-1.5 font-medium">Revised</th></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {TARGETS.map(([m, o, r]) => (
                    <tr key={m}><td className="py-2 pr-3">{m}</td><td className="py-2 pr-3">{o}</td><td className="py-2">{r}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card title="Model team">
            <ul className="space-y-1">
              <li>Diya Dipakkumar Gohil, Project Manager and Scrum Master</li>
              <li>Insha Sameer Shaikh, Product Owner and Clinical Business Analyst</li>
              <li>Emmanuel Ebute Musa, Data Scientist</li>
              <li>Jaswanth Kumar Reddy Chittem, ML and MLOps Engineer</li>
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
