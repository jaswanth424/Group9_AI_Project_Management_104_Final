import { ArrowRight, EyeOff, PauseCircle, Radio } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { useCareTeam, useStatus } from "../components/Layout";
import { Section, StatusPill, hourLabel, useApi } from "../components/ui";
import { visibleNav } from "../nav";

const MODE: Record<string, { title: string; text: string; icon: typeof Radio; box: string }> = {
  silent: { title: "Silent pilot", icon: EyeOff, box: "border-slate-200 bg-white",
    text: "Scores are recorded but not shown to staff. They are compared with real 30-day outcomes later." },
  live: { title: "Live scores", icon: Radio, box: "border-brand-100 bg-mint-soft",
    text: "Clinicians see the risk band and the main reasons on the discharge overview, and record a review for each patient." },
  paused: { title: "Score display paused", icon: PauseCircle, box: "border-amber-200 bg-[#fbf4e2]",
    text: "Score display is suspended. Normal discharge care continues for every patient." },
};

/** What each role does in the hospital, in one or two lines. */
const ROLE_GUIDE: Record<string, string> = {
  nurse: "Review each of today's discharges, decide on follow-up, and make the calls on the follow-up plan. You can disagree with a score, with a reason.",
  physician: "Review flagged patients and record a decision. You can disagree with a score, with a reason. The clinical lead watches how the model is doing on your unit.",
  case_manager: "Review flagged patients and run the follow-up plan within the unit's daily call slots.",
  clinical_lead: "Triage concerns, pause the score display when needed, review change records for the Model Risk Committee, and sign your checks on the go-live checklist.",
  data_scientist: "Watch model performance, calibration, drift and fairness. Raise target change records with evidence. Sign the silent-mode check.",
  mlops: "Run the simulation, inject faults, watch system health and data drift, manage incidents, and sign the technical check.",
  privacy_officer: "Read the audit log, follow incidents, and sign the privacy and legal check.",
  pm_sponsor: "Follow summary results, approve change records for the steering committee, and give final go-live approval.",
  sys_admin: "Configure the system: the live decision weight, operating rules, units, users and the simulation. You can view clinical screens but cannot record clinical decisions or sign governance items.",
};

const STEPS = [
  ["Simulation", "/simulation", "Load a starting point, or press play. About 20 patients go home each day and are scored at discharge."],
  ["Discharge overview", "/worklist", "In silent mode staff see patients but no scores. In live mode they see the band, the score and the reasons."],
  ["Model registry", "/registry", "The validation gate fails against the original targets, with the real values."],
  ["Target change records", "/change-records", "CR-001 is raised, reviewed and approved by three different roles."],
  ["Global rollout", "/rollout", "Go-live stays blocked until every check on the list is signed."],
  ["Follow-up plan", "/follow-ups", "Each follow-up a clinician arranges becomes a call with a priority and a person."],
  ["Monitoring", "/monitoring", "Outcomes arrive 30 days after discharge. Each measure shows its target, value, range and baseline."],
  ["Incidents", "/incidents", "A Critical concern opens an incident that needs the display paused within 1 hour."],
];

/** A ward clinician's shift, in order. */
const WARD_STEPS = [
  ["Discharge overview", "/worklist", "Start with pending reviews at the top of the queue. The highest scores come first."],
  ["Discharge overview", "/worklist", "Read the band, the main reasons and the facts from the record. Check the points to confirm before you decide."],
  ["Discharge overview", "/worklist", "Record your decision. Arrange follow-up, choose no extra follow-up, or disagree with the score and give a reason."],
  ["Follow-up plan", "/follow-ups", "Make the calls assigned to you. Log every call, including ones where nobody answered."],
  ["Report a concern", "", "If a score or the screen looks wrong, use Report a concern at the top of any page."],
];

interface MyConcern {
  id: number; category_label: string; description: string; status: string; severity: string | null;
  suggested_severity: string; response: string | null; created_hour: number;
}
const CONCERN_STATUS: Record<string, string> = {
  open: "Waiting for triage", triaged: "Triaged, answer pending", answered: "Answered",
};

function MyConcerns() {
  const { data } = useApi<MyConcern[]>(["concerns-mine"], "/api/concerns/mine", 5000);
  if (!data?.length) return null;
  return (
    <Section title="Concerns you reported" subtitle="The clinical lead triages each one within 1 business day and answers within 5 business days.">
      <ul className="divide-y divide-slate-100">
        {data.slice(0, 5).map((c) => (
          <li key={c.id} className="flex flex-wrap items-start justify-between gap-3 py-3 text-sm">
            <div className="min-w-0 flex-1">
              <div className="font-medium text-slate-900">{c.category_label}<span className="ml-2 font-normal text-slate-500">{hourLabel(c.created_hour)}</span></div>
              <p className="mt-0.5 text-slate-600">{c.description}</p>
              {c.response && <p className="mt-1.5 border-l-2 border-brand-300 pl-3 text-slate-700">{c.response}</p>}
            </div>
            <StatusPill status={c.status === "answered" ? "green" : "amber"} label={CONCERN_STATUS[c.status] ?? c.status} />
          </li>
        ))}
      </ul>
    </Section>
  );
}

function greeting(hourOfDay: number | undefined): string {
  if (hourOfDay === undefined) return "Welcome";
  if (hourOfDay < 12) return "Good morning";
  if (hourOfDay < 18) return "Good afternoon";
  return "Good evening";
}

export default function HomePage() {
  const { me } = useAuth();
  const { data: status } = useStatus();
  const { data: team } = useCareTeam();
  const pages = visibleNav(me?.permissions ?? []).filter((i) => i.path !== "/");
  const allowed = new Set(pages.map((p) => p.path));
  const mode = status?.unit ? MODE[status.unit.mode] : null;
  const name = me?.display_name ?? "";
  const first = name.startsWith("Dr. ") ? name : name.split(" ")[0];
  const clinical = me?.permissions.includes("worklist.view");
  // Staff who record reviews see their own shift. Everyone else sees how the whole system fits together.
  const ward = me?.permissions.includes("review.record") && !me?.permissions.includes("concerns.triage");
  return (
    <div className="space-y-7">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm text-slate-500">{me?.role_label}{me?.site_name ? `, ${me.site_name}` : ""}</p>
          <h1 className="mt-1 text-[34px] font-semibold leading-tight tracking-tight text-slate-900">{greeting(status?.sim.hour_of_day)}, {first}.</h1>
          <p className="mt-2 max-w-2xl text-[15px] leading-relaxed text-slate-600">
            This simulated hospital runs the Group 9 readmission model on adults with diabetes as they go home. The model ranks who
            may come back within 30 days and explains why. Clinicians decide what happens next.
          </p>
        </div>
        {clinical && (
          <Link to="/worklist" className="btn-primary px-5 py-3 text-[15px]">Open discharge overview<ArrowRight className="h-4 w-4" aria-hidden /></Link>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {mode && status?.unit && (
          <div className={`rounded-2xl border p-5 lg:col-span-2 ${mode.box}`}>
            <div className="flex items-center gap-2 text-sm text-slate-600"><mode.icon className="h-4 w-4" aria-hidden />{status.unit.site}, {status.unit.name}</div>
            <div className="mt-2 text-[22px] font-semibold text-slate-900">{mode.title}</div>
            <p className="mt-1 max-w-xl text-sm leading-relaxed text-slate-600">{mode.text}</p>
            {status.unit.pause_reason && <p className="mt-2 text-sm text-amber-800">Reason: {status.unit.pause_reason}</p>}
            {team && clinical && (
              <div className="mt-4 flex flex-wrap gap-6 border-t border-black/5 pt-4 text-sm">
                <div><div className="text-[26px] font-semibold tabular-nums">{team.counts["/worklist"] ?? 0}</div><div className="text-slate-500">reviews still to do today</div></div>
                <div><div className="text-[26px] font-semibold tabular-nums">{team.counts["/follow-ups"] ?? 0}</div><div className="text-slate-500">follow-up calls open</div></div>
                {team.counts["/incidents"] !== undefined && <div><div className="text-[26px] font-semibold tabular-nums">{team.counts["/incidents"]}</div><div className="text-slate-500">incidents open</div></div>}
              </div>
            )}
          </div>
        )}
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <div className="text-sm text-slate-500">Your part</div>
          <p className="mt-2 text-[15px] leading-relaxed text-slate-800">{me ? ROLE_GUIDE[me.role] : ""}</p>
          <p className="mt-3 text-xs text-slate-500">{status?.advisory}</p>
        </div>
      </div>

      <section>
        <h2 className="mb-3 text-[18px] font-semibold">Your screens</h2>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {pages.map(({ path, label, icon: Icon, blurb }) => (
            <Link key={path} to={path} className="group flex gap-3.5 rounded-2xl border border-slate-200 bg-white p-4 transition-colors hover:border-brand-300">
              <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-mint-soft text-brand-700"><Icon className="h-5 w-5" aria-hidden /></span>
              <span className="min-w-0">
                <span className="flex items-center gap-1 font-medium text-slate-900">{label}<ArrowRight className="h-3.5 w-3.5 opacity-0 transition-opacity group-hover:opacity-100" aria-hidden /></span>
                {blurb && <span className="mt-0.5 block text-[13px] leading-snug text-slate-500">{blurb}</span>}
              </span>
            </Link>
          ))}
        </div>
      </section>

      {me?.permissions.includes("concern.report") && <MyConcerns />}

      <Section
        title={ward ? "Your shift, step by step" : "How the system works, step by step"}
        subtitle={ward ? "The score helps you decide where to start. You decide what happens." : "Some steps belong to other roles. Sign out and pick another demo account to see them."}>
        <ol className="grid gap-x-8 gap-y-3 md:grid-cols-2">
          {(ward ? WARD_STEPS : STEPS).map(([label, path, text], i) => (
            <li key={i} className="flex gap-3 text-sm leading-relaxed">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-forest text-xs font-semibold text-white">{i + 1}</span>
              <span className="text-slate-600">
                {path && allowed.has(path) ? <Link to={path} className="font-medium text-brand-700 hover:underline">{label}</Link> : <span className="font-medium text-slate-900">{label}</span>}. {text}
              </span>
            </li>
          ))}
        </ol>
      </Section>
    </div>
  );
}
