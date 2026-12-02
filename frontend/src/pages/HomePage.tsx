import { ArrowRight, EyeOff, PauseCircle, Radio } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { ModeBadge, useCareTeam, useStatus } from "../components/Layout";
import { BandBadge, Section, StatusPill, fmtValue, hourLabel, useApi } from "../components/ui";
import { weekdayLabel, whenLabel } from "../dates";
import { count } from "../text";

const MODE: Record<string, { title: string; text: string; icon: typeof Radio; box: string; tag: string }> = {
  silent: { title: "Scores hidden", tag: "bg-slate-100 text-slate-700", icon: EyeOff, box: "border-slate-200 bg-white",
    text: "Scores are recorded but not shown. Give every patient the usual discharge care." },
  live: { title: "Scores on", tag: "bg-mint text-forest", icon: Radio, box: "border-brand-100 bg-mint-soft",
    text: "Each discharge shows a risk band and the main reasons. Review each patient and decide on follow-up." },
  paused: { title: "Scores paused", tag: "bg-white text-amber-800", icon: PauseCircle, box: "border-amber-200 bg-[#fbf4e2]",
    text: "Scores are not shown for now. Give every patient the usual discharge care." },
};

/** The system administrator's daily checks, in order. */
const STEPS: [string, string, string][] = [
  ["Incidents", "/incidents", "Triage new concerns. A Critical concern needs the scores paused within 1 hour."],
  ["Monitoring", "/monitoring", "Check each measure against the revised and original targets, plus drift and missing data."],
  ["Follow-up plan", "/follow-ups", "Check that calls are being made and none are overdue."],
  ["Fairness", "/fairness", "Recall and flag rates by age, sex and race, so no group is missed more than others."],
  ["Admin console", "/admin", "Turn a unit's scores on or hide them, with a reason. Every change is versioned."],
  ["Reports", "/reports", "Performance and usage reports for the governance meeting. The audit log keeps every action."],
];

const CONCERN_STATUS: Record<string, string> = {
  open: "Waiting for triage", triaged: "Triaged, answer pending", answered: "Answered",
};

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

function CountCard({ to, value, label, sub, warn }: { to: string; value: number | undefined; label: string; sub: string; warn?: boolean }) {
  return (
    <Link to={to} className="group rounded-2xl border border-slate-200 bg-white p-5 transition-colors hover:border-brand-300">
      <div className="flex items-center justify-between text-sm text-slate-500">
        {label}<ArrowRight className="h-4 w-4 text-slate-300 group-hover:text-brand-600" aria-hidden />
      </div>
      <div className={`mt-2 text-[32px] font-semibold leading-none tabular-nums ${warn && value ? "text-risk-high" : "text-slate-900"}`}>{value ?? "-"}</div>
      <div className="mt-2 text-[13px] text-slate-500">{sub}</div>
    </Link>
  );
}

function Empty({ children }: { children: string }) {
  return <p className="py-6 text-center text-sm text-slate-500">{children}</p>;
}

// ---- discharge nurse ------------------------------------------------------------------------------

interface Row {
  id: number; name: string; room: string; discharge_hour: number; today: boolean; visible: boolean;
  band: string | null; score: number | null; top_reason: string | null; review_status: string;
}
interface Worklist { rows: Row[]; slots_left: number; unit: { name: string; mode: string } }
interface PlanCall {
  review: { id: number; assigned_to: string | null; follow_up_type: string; priority: string | null; attempts?: number };
  patient: { id: number; name: string }; band: string; due_hour: number; overdue: boolean;
}
interface MyConcern {
  id: number; category_label: string; description: string; status: string; response: string | null; created_hour: number;
}

const BAND_ORDER: Record<string, number> = { High: 0, Moderate: 1, Low: 2 };

function NextToReview({ rows, live }: { rows: Row[]; live: boolean }) {
  const pending = rows.filter((r) => r.today && r.review_status === "not_reviewed")
    .sort((a, b) => (BAND_ORDER[a.band ?? "Low"] - BAND_ORDER[b.band ?? "Low"]) || (b.score ?? 0) - (a.score ?? 0))
    .slice(0, 6);
  return (
    <Section title="Next to review" subtitle={live ? "Today's discharges still waiting, High band first." : "Today's discharges still waiting."}
      actions={<Link to="/worklist" className="text-sm font-medium text-brand-700 hover:underline">All patients</Link>}>
      {pending.length === 0 ? <Empty>Every discharge so far today has been reviewed.</Empty> : (
        <ul className="divide-y divide-slate-100">
          {pending.map((r) => (
            <li key={r.id}>
              <Link to={`/worklist?patient=${r.id}`} className="flex items-center gap-3 py-3 hover:bg-slate-50">
                <div className="min-w-0 flex-1">
                  <div className="font-medium text-slate-900">{r.name}</div>
                  <div className="truncate text-[13px] text-slate-500">
                    Room {r.room}, went home at {hourLabel(r.discharge_hour).split(", ")[1]}{live && r.top_reason ? `. ${r.top_reason}` : ""}
                  </div>
                </div>
                {live && r.visible && <BandBadge band={r.band} />}
                <ArrowRight className="h-4 w-4 shrink-0 text-slate-300" aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function TodayOnUnit({ wl, live }: { wl: Worklist; live: boolean }) {
  const today = wl.rows.filter((r) => r.today);
  const done = today.filter((r) => r.review_status !== "not_reviewed").length;
  const bands = ["High", "Moderate", "Low"].map((b) => ({ band: b, n: today.filter((r) => r.visible && r.band === b).length }));
  const most = Math.max(1, ...bands.map((b) => b.n));
  const BAR: Record<string, string> = { High: "bg-risk-high-bar", Moderate: "bg-risk-mod-bar", Low: "bg-risk-low-bar" };
  return (
    <Section title={`Today on ${wl.unit.name}`}>
      <dl className="grid grid-cols-2 gap-3 pb-1">
        <div><dt className="text-[13px] text-slate-500">Gone home so far</dt><dd className="text-2xl font-semibold tabular-nums">{today.length}</dd></div>
        <div><dt className="text-[13px] text-slate-500">Call slots left</dt><dd className="text-2xl font-semibold tabular-nums">{wl.slots_left}</dd></div>
      </dl>
      <div className="mt-3">
        <div className="flex justify-between text-[13px] text-slate-500"><span>Reviews done</span><span className="tabular-nums">{done} of {today.length}</span></div>
        <div className="mt-1.5 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-600" style={{ width: `${today.length ? (done / today.length) * 100 : 0}%` }} /></div>
      </div>
      {live && (
        <div className="mt-4 space-y-2">
          {bands.map((b) => (
            <div key={b.band} className="flex items-center gap-3 text-sm">
              <span className="w-20 text-slate-600">{b.band}</span>
              <div className="h-2 flex-1 rounded-full bg-slate-100"><div className={`h-2 rounded-full ${BAR[b.band]}`} style={{ width: `${(b.n / most) * 100}%` }} /></div>
              <span className="w-6 text-right tabular-nums text-slate-700">{b.n}</span>
            </div>
          ))}
        </div>
      )}
    </Section>
  );
}

function MyCalls({ calls, nowHour }: { calls: PlanCall[]; nowHour: number }) {
  return (
    <Section title="My calls" subtitle="Open follow-up calls in your name, and any call that is overdue."
      actions={<Link to="/follow-ups" className="text-sm font-medium text-brand-700 hover:underline">Follow-up plan</Link>}>
      {calls.length === 0 ? <Empty>No calls waiting for you.</Empty> : (
        <ul className="divide-y divide-slate-100">
          {calls.slice(0, 5).map((c) => (
            <li key={c.review.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-3 text-sm">
              <div className="min-w-0 flex-1">
                <div className="font-medium text-slate-900">{c.patient.name}</div>
                <div className="text-[13px] text-slate-500">{c.review.follow_up_type}{c.review.priority ? `, ${c.review.priority} priority` : ""}</div>
              </div>
              {c.overdue ? <StatusPill status="red" label="Overdue" /> : <span className="text-[13px] text-slate-500">Due {whenLabel(c.due_hour, nowHour)}</span>}
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function BandGuide() {
  return (
    <Section title="Reading the risk band">
      <dl className="space-y-3 text-sm">
        <div className="flex items-start gap-3"><dt className="w-24 shrink-0"><BandBadge band="High" /></dt><dd className="text-slate-600">Higher risk of coming back within 30 days. Plan follow-up unless you have a reason not to.</dd></div>
        <div className="flex items-start gap-3"><dt className="w-24 shrink-0"><BandBadge band="Moderate" /></dt><dd className="text-slate-600">Readmission possible, but later than 30 days.</dd></div>
        <div className="flex items-start gap-3"><dt className="w-24 shrink-0"><BandBadge band="Low" /></dt><dd className="text-slate-600">No readmission predicted. Usual discharge care.</dd></div>
      </dl>
      <p className="mt-3 border-t border-slate-100 pt-3 text-[13px] leading-relaxed text-slate-500">
        The score ranks patients for review. It is not a chance of readmission. The model misses about half of early readmissions, so a Low band does not mean the patient is safe.
      </p>
    </Section>
  );
}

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

function NurseHome({ first }: { first: string }) {
  const { me } = useAuth();
  const { data: status } = useStatus();
  const { data: team } = useCareTeam();
  const { data: wl } = useApi<Worklist>(["worklist-home"], "/api/worklist", 3000);
  const { data: plan } = useApi<{ open: PlanCall[]; hour: number }>(["follow-ups", null], "/api/follow-ups", 3000);
  const mineOrOverdue = (plan?.open ?? []).filter((c) => c.review.assigned_to === me?.display_name || c.overdue)
    .sort((a, b) => Number(b.overdue) - Number(a.overdue) || a.due_hour - b.due_hour);
  const mine = plan?.open.filter((c) => c.review.assigned_to === me?.display_name).length;
  const overdue = plan?.open.filter((c) => c.overdue).length;
  const live = wl?.unit.mode === "live";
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
          <CountCard to="/worklist" value={team?.counts["/worklist"]} label="Reviews to do today" sub="Today's discharges waiting for review" />
          <CountCard to="/follow-ups" value={mine} label="Calls assigned to me" sub="Open follow-up calls in your name" />
          <CountCard to="/follow-ups" value={overdue} label="Overdue calls" sub="Open for more than 48 hours" warn />
        </div>
      </section>
      {/* Two columns that stack on their own, so a short card never leaves a gap beside a long one */}
      <div className="grid items-start gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          {wl && <NextToReview rows={wl.rows} live={live} />}
          <MyCalls calls={mineOrOverdue} nowHour={plan?.hour ?? 0} />
        </div>
        <div className="space-y-6">
          {wl && <TodayOnUnit wl={wl} live={live} />}
          <BandGuide />
        </div>
      </div>
      <MyConcerns />
    </div>
  );
}

// ---- system administrator -------------------------------------------------------------------------

interface Overview {
  as_of_hour: number;
  attention: { incidents_open: number; critical_open: number; concerns_waiting: number; overdue_calls: number };
  incidents: { id: number; severity: string; title: string; site: string; opened_hour: number; pause_required: boolean; paused: boolean }[];
  units: { site: string; unit: string; mode: string; feed_active: boolean; pause_reason: string | null }[];
  model: { enough: boolean; n_outcomes: number; is_standin: boolean; counts: { red: number; amber: number; green: number };
    measures: { key: string; label: string; value: number | null; format: string; status: string; approved_target: string; original_target: string }[] };
  today: { discharges: number; reviews: number; disagree: number; sign_ins: number; score_views: number };
  recent: { hour: number; who: string; role_label: string; text: string }[];
}

const SEVERITY_TONE: Record<string, string> = { Critical: "red", High: "red", Medium: "amber", Low: "gray" };

function AdminHome({ first }: { first: string }) {
  const { me } = useAuth();
  const { data: status } = useStatus();
  const { data: o } = useApi<Overview>(["overview"], "/api/overview", 4000);
  const flagged = o ? o.model.counts.red + o.model.counts.amber : undefined;
  return (
    <div className="space-y-6">
      <div>
        <p className="text-sm text-slate-500">{status ? weekdayLabel(status.sim.day) : ""}{me?.role_label ? `, ${me.role_label}` : ""}</p>
        <h1 className="mt-1 text-[34px] font-semibold leading-tight tracking-tight text-slate-900">{greeting(status?.sim.hour_of_day)}, {first}.</h1>
      </div>
      <section>
        <h2 className="mb-3 text-[18px] font-semibold">Needs attention</h2>
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <CountCard to="/incidents" value={o?.attention.incidents_open} label="Open incidents"
            sub={o?.attention.critical_open ? `${count(o.attention.critical_open, "Critical incident")} open` : "None Critical"} warn={!!o?.attention.critical_open} />
          <CountCard to="/incidents?tab=concerns" value={o?.attention.concerns_waiting} label="Concerns to triage" sub="Due within 1 business day" warn />
          <CountCard to="/follow-ups" value={o?.attention.overdue_calls} label="Overdue calls" sub="Follow-up calls open over 48 hours" warn />
          <CountCard to="/monitoring" value={flagged} label="Measures to check" sub="Amber or red on Monitoring" warn />
        </div>
      </section>
      {o && (
        <>
          <div className="grid items-start gap-6 lg:grid-cols-3">
            <div className="space-y-6 lg:col-span-2">
              <Section title="Model health"
                subtitle={o.model.enough ? `Last 30 days, ${count(o.model.n_outcomes, "outcome")} arrived. All sites.` : "Not enough outcomes yet. Outcomes arrive 30 days after discharge."}
                actions={<Link to="/monitoring" className="text-sm font-medium text-brand-700 hover:underline">Monitoring</Link>}>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead><tr className="border-b border-slate-100"><th className="th">Measure</th><th className="th text-right">Value</th><th className="th">Revised target (CR-001)</th><th className="th">Original target</th><th className="th">Status</th></tr></thead>
                    <tbody className="divide-y divide-slate-100">
                      {o.model.measures.map((m) => (
                        <tr key={m.key}>
                          <td className="td">{m.label}</td>
                          <td className="td text-right tabular-nums">{fmtValue(m.value, m.format)}</td>
                          <td className="td text-slate-600">{m.approved_target}</td>
                          <td className="td text-slate-600">{m.original_target}</td>
                          <td className="td"><StatusPill status={m.status} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {o.model.is_standin && <p className="mt-2 text-xs text-slate-500">Results from the current model build. The validated model gives recall 0.489, AUC 0.66 and 29.1% flagged.</p>}
              </Section>
              <Section title="Recent changes" subtitle="Score display, settings, incidents and user changes. Every entry is in the audit log."
                actions={<Link to="/audit" className="text-sm font-medium text-brand-700 hover:underline">Audit log</Link>}>
                {o.recent.length === 0 ? <Empty>No changes yet.</Empty> : (
                  <ul className="divide-y divide-slate-100">
                    {o.recent.map((r, i) => (
                      <li key={i} className="flex flex-wrap gap-x-4 gap-y-0.5 py-2.5 text-sm">
                        <span className="w-32 shrink-0 tabular-nums text-slate-500">{whenLabel(r.hour, o.as_of_hour)}</span>
                        <span className="min-w-0 flex-1 text-slate-700"><span className="font-medium text-slate-900">{r.who}</span>. {r.text}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </Section>
            </div>
            <div className="space-y-6">
              <Section title="Units" actions={<Link to="/admin?tab=units" className="text-sm font-medium text-brand-700 hover:underline">Manage</Link>}>
                <ul className="divide-y divide-slate-100">
                  {o.units.map((u) => (
                    <li key={`${u.site}-${u.unit}`} className="flex items-start justify-between gap-3 py-3 text-sm">
                      <div className="min-w-0">
                        <div className="font-medium text-slate-900">{u.unit}</div>
                        <div className="text-[13px] text-slate-500">{u.site}. Discharge feed {u.feed_active ? "on" : "off"}</div>
                      </div>
                      <ModeBadge mode={u.mode} />
                    </li>
                  ))}
                </ul>
              </Section>
              <Section title="Today">
                <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
                  {[["Discharges", o.today.discharges], ["Reviews", o.today.reviews], ["Disagreed with score", o.today.disagree],
                    ["Sign-ins", o.today.sign_ins], ["Score views", o.today.score_views]].map(([label, v]) => (
                    <div key={label as string}><dt className="text-[13px] text-slate-500">{label}</dt><dd className="text-xl font-semibold tabular-nums">{v}</dd></div>
                  ))}
                </dl>
              </Section>
              {o.incidents.length > 0 && (
                <Section title="Open incidents">
                  <ul className="divide-y divide-slate-100">
                    {o.incidents.map((i) => (
                      <li key={i.id} className="py-2.5 text-sm">
                        <div className="flex items-center gap-2"><StatusPill status={SEVERITY_TONE[i.severity] ?? "gray"} label={i.severity} /><span className="text-[13px] text-slate-500">{i.site}</span></div>
                        <Link to="/incidents" className="mt-1 block text-slate-800 hover:underline">{i.title}</Link>
                      </li>
                    ))}
                  </ul>
                </Section>
              )}
            </div>
          </div>
        </>
      )}
      <Section title="Daily checks" subtitle="What the system administrator looks at each day, in order.">
        <ol className="grid gap-x-8 gap-y-3 md:grid-cols-2">
          {STEPS.map(([label, path, text], i) => (
            <li key={label} className="flex gap-3 text-sm leading-relaxed">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-forest text-xs font-semibold text-white">{i + 1}</span>
              <span className="text-slate-600"><Link to={path} className="font-medium text-brand-700 hover:underline">{label}</Link>. {text}</span>
            </li>
          ))}
        </ol>
      </Section>
    </div>
  );
}

export default function HomePage() {
  const { me } = useAuth();
  const name = me?.display_name ?? "";
  const first = name.startsWith("Dr. ") ? name : name.split(" ")[0];
  // Staff who record reviews see their shift. The administrator sees the system.
  const ward = me?.permissions.includes("review.record") && !me?.permissions.includes("concerns.triage");
  return ward ? <NurseHome first={first} /> : <AdminHome first={first} />;
}
