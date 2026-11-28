import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { useStatus, ModeBadge } from "../components/Layout";
import { Section } from "../components/ui";
import { visibleNav } from "../nav";

const MODE_TEXT: Record<string, string> = {
  silent: "Silent pilot. Scores are being recorded but not shown to staff. They are compared with real 30-day outcomes later.",
  live: "Live. Clinicians see the risk band and the main reasons on the worklist.",
  paused: "Paused. Score display is suspended. Normal discharge care continues.",
};

/** What each role does in the hospital, in one or two lines. */
const ROLE_GUIDE: Record<string, string> = {
  nurse: "Check today's discharges on the worklist, read the band and the main factors, and record a decision for each flagged patient. You can disagree with a score, with a reason.",
  physician: "Review flagged patients and record a decision. Monitoring shows summary results for your unit.",
  case_manager: "Review flagged patients and arrange follow-up within the unit's daily capacity.",
  clinical_lead: "Triage concerns, pause the score display when needed, review change records for the Model Risk Committee, and sign your checks on the go-live checklist.",
  data_scientist: "Watch model performance, calibration, drift and fairness. Raise target change records with evidence. Sign the silent-mode check.",
  mlops: "Run the simulation, inject faults, watch system health and data drift, manage incidents, and sign the technical check.",
  privacy_officer: "Read the audit log, follow incidents, and sign the privacy and legal check.",
  pm_sponsor: "Follow summary results, approve change records for the steering committee, and give final go-live approval.",
  sys_admin: "Configure the system: the live decision weight, operating rules, units, users and the simulation. You can view clinical screens but cannot record clinical decisions or sign governance items.",
};

const DEMO_PATH = [
  ["Simulation", "/simulation", "Load a starting point, or press play. Each day 20 patients are discharged and scored."],
  ["Worklist", "/worklist", "In silent mode staff see patients but no scores. In live mode they see the band, score and reasons."],
  ["Model registry", "/registry", "The validation gate fails against the original targets, with the real values."],
  ["Target change records", "/change-records", "CR-001 is raised, reviewed and approved by three different roles."],
  ["Global rollout", "/rollout", "Go-live stays blocked until every check on the list is signed."],
  ["Monitoring", "/monitoring", "Outcomes arrive 30 days after discharge. Measures show target, value, range and baseline."],
  ["Incidents", "/incidents", "A Critical concern opens an incident that needs the display paused within 1 hour."],
  ["Admin console", "/admin", "The admin moves the live weight, sees the projected trade-off first, and can roll back."],
];

export default function HomePage() {
  const { me } = useAuth();
  const { data: status } = useStatus();
  const pages = visibleNav(me?.permissions ?? []).filter((i) => i.path !== "/");
  const allowed = new Set(pages.map((p) => p.path));
  return (
    <div className="max-w-5xl space-y-5">
      <div>
        <h1 className="text-xl font-semibold">Welcome, {me?.display_name}</h1>
        <p className="text-sm text-slate-500">{me?.role_label}{me?.site_name ? `, ${me.site_name}` : ""}</p>
      </div>
      <p className="max-w-3xl text-sm text-slate-700">
        This is a simulation of the Group 9 early readmission risk dashboard for adults with diabetes. At discharge, a LightGBM model
        ranks each patient's risk of coming back within 30 days and explains the main factors. Clinicians decide what to do.
      </p>

      {status?.unit && (
        <div className="card p-5">
          <div className="mb-1 flex items-center gap-2">
            <span className="text-sm font-semibold">{status.unit.site}, {status.unit.name}</span>
            <ModeBadge mode={status.unit.mode} />
          </div>
          <p className="text-sm text-slate-600">{MODE_TEXT[status.unit.mode]}</p>
          {status.unit.pause_reason && <p className="mt-1 text-sm text-amber-800">Reason: {status.unit.pause_reason}</p>}
        </div>
      )}

      {me && <Section title="Your part"><p className="text-sm text-slate-700">{ROLE_GUIDE[me.role]}</p></Section>}

      <Section title="Your screens">
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {pages.map(({ path, label, icon: Icon }) => (
            <Link key={path} to={path}
              className="flex items-center gap-2 rounded-md border border-slate-200 px-3 py-2 text-sm hover:border-brand-500 hover:bg-brand-50">
              <Icon className="h-4 w-4 text-brand-600" aria-hidden />
              <span className="flex-1">{label}</span>
            </Link>
          ))}
        </div>
      </Section>

      <Section title="How the system works, step by step">
        <ol className="space-y-2">
          {DEMO_PATH.map(([label, path, text], i) => (
            <li key={path} className="flex gap-3 text-sm">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">{i + 1}</span>
              <span>{allowed.has(path) ? <Link to={path} className="font-medium text-brand-700 hover:underline">{label}</Link> : <span className="font-medium">{label}</span>}: {text}</span>
            </li>
          ))}
        </ol>
        <p className="mt-3 text-xs text-slate-500">Some steps belong to other roles. Sign out and pick another demo account to see them.</p>
      </Section>

      <p className="text-xs text-slate-500">{status?.advisory}</p>
    </div>
  );
}
