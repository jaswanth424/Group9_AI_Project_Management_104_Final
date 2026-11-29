import type { ReactNode } from "react";

const RESULTS: [string, string][] = [
  ["Readmitted within 30 days, share caught (recall)", "48.9% (1,127 of 2,305)"],
  ["Flagged patients readmitted within 30 days (precision)", "19.3%"],
  ["Ranking quality for early readmission (ROC AUC)", "0.66"],
  ["Share of discharges flagged", "29.1%"],
  ["Improvement over flagging at random (lift)", "1.68 times"],
];

const TARGETS: [string, string, string][] = [
  ["Early readmission ROC AUC", "At least 0.75", "At least 0.65"],
  ["Early readmission recall", "At least 80%", "At least 45%"],
  ["Share of discharges flagged", "To be agreed with clinicians", "At most 30%"],
  ["Lift over chance", "None", "At least 1.5 times"],
  ["Fairness gaps", "Under 5 points, above 10 blocks go-live", "Unchanged"],
];

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="card p-5">
      <h2 className="mb-3 text-sm font-semibold">{title}</h2>
      <div className="space-y-2 text-sm leading-relaxed text-slate-700">{children}</div>
    </section>
  );
}

export default function AboutPage() {
  return (
    <div className="max-w-4xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold">About this model</h1>
        <p className="text-sm text-slate-500">
          LightGBM, three classes (no readmission, within 30 days, after 30 days), version readmit-lgbm-tier3-v1.
          Built by Group 9, MAI 104 AI Project Management, Seneca Polytechnic.
        </p>
      </div>

      <Section title="What the score means">
        <p>
          A High band means the model predicts readmission within 30 days. It is a prompt to consider extra follow-up,
          such as a call within 48 hours or a medication review. It is not a diagnosis.
        </p>
        <p>
          The model misses about half of early readmissions. A Low band does not mean a patient is safe. Every patient
          still gets normal discharge care, and a clinician decides in every case.
        </p>
        <p>
          The relative score is not a percentage chance. The model was trained with class weights, which push the
          scores for the rare class upward, so they are not calibrated.
        </p>
      </Section>

      <Section title="Results on the held-out test set (20,075 encounters)">
        <div className="overflow-x-auto">
        <table className="w-full">
          <tbody className="divide-y divide-slate-100">
            {RESULTS.map(([k, v]) => (
              <tr key={k}>
                <td className="py-1.5 pr-4">{k}</td>
                <td className="py-1.5 text-right font-medium tabular-nums">{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </Section>

      <Section title="Targets: original and revised (change record CR-001)">
        <p>
          The model does not meet the original project targets. The team revised them openly through a change record.
          The revised targets describe a tool that helps staff aim limited follow-up time at higher-risk patients. They
          are provisional and are reviewed at checkpoint CP6 against real pilot outcomes.
        </p>
        <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="text-left text-[13px] text-slate-500">
              <th className="py-1.5">Measure</th>
              <th className="py-1.5">Original</th>
              <th className="py-1.5">Revised</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {TARGETS.map(([m, o, r]) => (
              <tr key={m}>
                <td className="py-1.5 pr-4">{m}</td>
                <td className="py-1.5 pr-4">{o}</td>
                <td className="py-1.5">{r}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </Section>

      <Section title="Model limitations">
        <ul className="list-disc space-y-1 pl-5">
          <li>Performance is below the original targets. It misses about half of early readmissions and raises many false alarms.</li>
          <li>It struggles to tell readmission within 30 days from readmission after 30 days.</li>
          <li>Discharge-related inputs, such as discharge destination, must be known at the time of scoring. If they are not, results are overstated.</li>
          <li>The reasons shown come from SHAP. They show association, not cause. Some patterns, such as a respiratory main diagnosis lowering the score, need clinical review.</li>
        </ul>
      </Section>

      <Section title="Data limitations">
        <ul className="list-disc space-y-1 pl-5">
          <li>The data comes from US hospitals between 1999 and 2008, not Ontario. Care, coding (ICD-9, where Canada uses ICD-10-CA) and populations differ.</li>
          <li>Readmissions to other hospitals are not captured. Social factors such as housing, support and income are not in the data.</li>
          <li>Race is recorded inconsistently, and 2.2% is Unknown. Fairness results for small groups are unreliable.</li>
          <li>Some patients have more than one encounter. The split keeps each patient in one set, but in real use earlier stays inform later ones.</li>
        </ul>
      </Section>

      <Section title="About this simulation">
        <ul className="list-disc space-y-1 pl-5">
          <li>This is a course project. There is no real hospital integration, security accreditation or clinical validation.</li>
          <li>Patients are drawn from the held-out test set. Names, record numbers and dates are made up.</li>
          <li>Outcomes come from historical labels, so drift appears only when it is injected for a demo.</li>
          <li>Thresholds such as the follow-up capacity and the minimum group size are still to be agreed with clinicians.</li>
        </ul>
      </Section>

      <Section title="Project team">
        <p>
          Diya Dipakkumar Gohil (Project Manager and Scrum Master), Insha Sameer Shaikh (Product Owner and Clinical
          Business Analyst), Emmanuel Ebute Musa (Data Scientist), Jaswanth Kumar Reddy Chittem (ML and MLOps Engineer).
        </p>
      </Section>
    </div>
  );
}
