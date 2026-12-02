import { ArrowRight, EyeOff, PauseCircle, Radio } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { useCareTeam, useStatus } from "../components/Layout";
import { Section, StatusPill, hourLabel, useApi } from "../components/ui";
import { weekdayLabel } from "../dates";
import { visibleNav } from "../nav";

const MODE: Record<string, { title: string; text: string; icon: typeof Radio; box: string; tag: string }> = {
  silent: { title: "Scores hidden", tag: "bg-slate-100 text-slate-700", icon: EyeOff, box: "border-slate-200 bg-white",
    text: "Scores are recorded but not shown. Give every patient the usual discharge care." },
  live: { title: "Scores on", tag: "bg-mint text-forest", icon: Radio, box: "border-brand-100 bg-mint-soft",
    text: "Each discharge shows a risk band and the main reasons. Review each patient and decide on follow-up." },
  paused: { title: "Scores paused", tag: "bg-white text-amber-800", icon: PauseCircle, box: "border-amber-200 bg-[#fbf4e2]",
    text: "Scores are not shown for now. Give every patient the usual discharge care." },
};

/** The system administrator's daily checks, in order. */
const STEPS = [
  ["Admin console", "/admin", "Check the units. Switch a unit's scores on once its nurses are trained, with a reason."],
  ["Discharge overview", "/worklist", "See what the nurses see: today's discharges, the band and the reasons."],
  ["Follow-up plan", "/follow-ups", "Check that calls are being made and none are overdue."],
  ["Monitoring", "/monitoring", "Outcomes arrive 30 days after discharge. Each measure shows its value, range and baseline against the original and revised targets."],
  ["Fairness", "/fairness", "Recall and flag rates by age, sex and race, so no group is missed more than others."],
  ["Incidents", "/incidents", "Triage the nurses' concerns. A Critical concern needs the scores paused within 1 hour."],
  ["Reports", "/reports", "Performance and usage reports. The audit log keeps every action."],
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
    <Section title="My concerns" subtitle="The system administrator triages each one within 1 business day and answers within 5 business days.">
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

function UnitStatus() {
  const { data: status } = useStatus();
  const mode = status?.unit ? MODE[status.unit.mode] : null;
  if (!mode || !status?.unit) return null;
  return (
    <div className={`flex items-start gap-3.5 rounded-2xl border p-5 ${mode.box}`}>
      <mode.icon className="mt-0.5 h-5 w-5 shrink-0 text-slate-600" aria-hidden />
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-semibold text-slate-900">{status.unit.site}, {status.unit.name}</span>
          <span className={`rounded-md px-2 py-0.5 text-xs font-medium ${mode.tag}`}>{mode.title}</span>
        </div>
        <p className="mt-1 text-sm leading-relaxed text-slate-600">{mode.text}</p>
        {status.unit.pause_reason && <p className="mt-1 text-sm text-amber-800">Reason: {status.unit.pause_reason}</p>}
      </div>
    </div>
  );
}

function TodoCard({ to, count, label, sub, warn }: { to: string; count: number | undefined; label: string; sub: string; warn?: boolean }) {
  return (
    <Link to={to} className="group rounded-2xl border border-slate-200 bg-white p-5 transition-colors hover:border-brand-300">
      <div className="flex items-center justify-between text-sm text-slate-500">
        {label}<ArrowRight className="h-4 w-4 text-slate-300 group-hover:text-brand-600" aria-hidden />
      </div>
      <div className={`mt-2 text-[32px] font-semibold leading-none tabular-nums ${warn && count ? "text-risk-high" : "text-slate-900"}`}>{count ?? "-"}</div>
      <div className="mt-2 text-[13px] text-slate-500">{sub}</div>
    </Link>
  );
}

interface PlanCall { review: { assigned_to: string | null }; overdue: boolean }

function NurseHome({ first }: { first: string }) {
  const { me } = useAuth();
  const { data: status } = useStatus();
  const { data: team } = useCareTeam();
  const { data: plan } = useApi<{ open: PlanCall[] }>(["follow-ups", null], "/api/follow-ups", 3000);
  const mine = plan?.open.filter((c) => c.review.assigned_to === me?.display_name).length;
  const overdue = plan?.open.filter((c) => c.overdue).length;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm text-slate-500">
            {status ? weekdayLabel(status.sim.day) : ""}{team ? `, ${team.unit}, ${team.shift.charAt(0).toLowerCase()}${team.shift.slice(1)}` : ""}
          </p>
          <h1 className="mt-1 text-[34px] font-semibold leading-tight tracking-tight text-slate-900">{greeting(status?.sim.hour_of_day)}, {first}.</h1>
        </div>
        <Link to="/worklist" className="btn-primary px-5 py-3 text-[15px]">Open discharge overview<ArrowRight className="h-4 w-4" aria-hidden /></Link>
      </div>
      <UnitStatus />
      <section>
        <h2 className="mb-3 text-[18px] font-semibold">To do now</h2>
        <div className="grid gap-3 sm:grid-cols-3">
          <TodoCard to="/worklist" count={team?.counts["/worklist"]} label="Reviews to do today" sub="Today's discharges waiting for review" />
          <TodoCard to="/follow-ups" count={mine} label="Calls assigned to me" sub="Open follow-up calls in your name" />
          <TodoCard to="/follow-ups" count={overdue} label="Overdue calls" sub="Open for more than 48 hours" warn />
        </div>
      </section>
      <MyConcerns />
    </div>
  );
}

export default function HomePage() {
  const { me } = useAuth();
  const { data: status } = useStatus();
  const pages = visibleNav(me?.permissions ?? []).filter((i) => i.path !== "/");
  const allowed = new Set(pages.map((p) => p.path));
  const name = me?.display_name ?? "";
  const first = name.startsWith("Dr. ") ? name : name.split(" ")[0];
  // Staff who record reviews see their shift. The administrator sees the system.
  const ward = me?.permissions.includes("review.record") && !me?.permissions.includes("concerns.triage");
  if (ward) return <NurseHome first={first} />;
  return (
    <div className="space-y-7">
      <div>
        <p className="text-sm text-slate-500">{status ? weekdayLabel(status.sim.day) : ""}{me?.role_label ? `, ${me.role_label}` : ""}</p>
        <h1 className="mt-1 text-[34px] font-semibold leading-tight tracking-tight text-slate-900">{greeting(status?.sim.hour_of_day)}, {first}.</h1>
      </div>
      <UnitStatus />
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
      <Section title="Daily checks" subtitle="What the system administrator looks at each day.">
        <ol className="grid gap-x-8 gap-y-3 md:grid-cols-2">
          {STEPS.map(([label, path, text], i) => (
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
