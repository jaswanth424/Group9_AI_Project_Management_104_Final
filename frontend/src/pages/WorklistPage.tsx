import { ArrowDown, ArrowDownWideNarrow, ArrowUp, Check, ClipboardPen, ClipboardCheck, EyeOff, PauseCircle, Pencil, Phone, PhoneOutgoing, Search, ShieldCheck, TriangleAlert, Users } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth";
import { PatientPanel, dischargeLabel } from "../components/PatientSummary";
import {
  Avatar, BAND_BAR, BandBadge, HandEntryTag, Empty, ErrorText, Loading, Modal, Note, PageHeader, PriorityText, ReasonField, SiteSelect,
  Stat, Tabs, Tip, errorText, hourLabel, useAction, useApi,
} from "../components/ui";
import { REVIEW_FILTERS, type ReviewFilter, dischargeLine, matchesReview, splitReason } from "../queue";

interface Row {
  id: number; name: string; mrn: string; discharge_hour: number; today: boolean; age: string; sex: string;
  initials: string; room: string; manual: boolean; length_of_stay: number; disposition: string; scored: boolean; visible: boolean;
  band: string | null; score: number | null; top_reason: string | null; review_status: string | null;
  priority: string | null; suggested_priority: string | null;
}
interface Worklist {
  unit: { id: number; name: string; mode: string; site: string; site_id: number; follow_up_capacity: number;
    pause_reason: string | null; paused_at_hour: number | null };
  hour: number; rows: Row[]; flag_note: string; silent_text: string; score_tooltip: string; advisory: string;
  flagged_today: number; over_capacity: boolean; can_review: boolean; can_edit_capacity: boolean;
  planned_today: number; slots_left: number;
}

type BandTab = "all" | "High" | "Moderate" | "Low";

function ReviewCell({ status }: { status: string | null }) {
  if (status === null) return <span className="text-xs text-slate-400">Not shown</span>;
  if (status === "not_reviewed") return <span className="text-sm text-slate-500">Pending</span>;
  if (status === "follow_up") return <span className="inline-flex items-center gap-1 whitespace-nowrap text-sm text-brand-700"><Phone className="h-3.5 w-3.5" aria-hidden />Call planned</span>;
  if (status === "call_done") return <span className="inline-flex items-center gap-1 whitespace-nowrap text-sm text-slate-700"><PhoneOutgoing className="h-3.5 w-3.5 text-brand-500" aria-hidden />Call done</span>;
  return <span className="inline-flex items-center gap-1 whitespace-nowrap text-sm text-slate-700"><Check className="h-3.5 w-3.5 text-brand-500" aria-hidden />Reviewed</span>;
}

function ReasonCell({ text }: { text: string | null }) {
  const r = splitReason(text);
  if (!r) return <span className="text-xs text-slate-400">None</span>;
  const Icon = r.direction === "down" ? ArrowDown : ArrowUp;
  return (
    <span className="flex max-w-[9.75rem] items-start gap-1.5 text-xs leading-snug text-slate-600" title={text ?? undefined}>
      {r.direction && <Icon className={`mt-px h-3.5 w-3.5 shrink-0 ${r.direction === "up" ? "text-risk-high" : "text-brand-600"}`}
        aria-label={r.direction === "up" ? "Raises the score" : "Lowers the score"} />}
      <span className="line-clamp-2">{r.text}</span>
    </span>
  );
}

function CapacityEditor({ unitId, value, onClose }: { unitId: number; value: number; onClose: () => void }) {
  const act = useAction();
  const [n, setN] = useState(value);
  const [reason, setReason] = useState("");
  useEffect(() => { if (act.isSuccess) onClose(); }, [act.isSuccess, onClose]);
  return (
    <Modal title="Follow-up call slots per day" onClose={onClose}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); act.mutate({ path: `/api/admin/units/${unitId}`, body: { follow_up_capacity: n, reason } }); }}>
        <div><label className="label">Calls the unit can make each day</label>
          <input type="number" min={0} max={100} className="input w-32" value={n} onChange={(e) => setN(Number(e.target.value))} /></div>
        <ReasonField value={reason} onChange={setReason} />
        <ErrorText error={act.error} />
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button className="btn-primary" disabled={reason.trim().length < 3 || act.isPending}>Save</button>
        </div>
      </form>
    </Modal>
  );
}

function CohortBar({ rows }: { rows: Row[] }) {
  const counts = (["High", "Moderate", "Low"] as const).map((b) => ({ b, n: rows.filter((r) => r.band === b).length }));
  const total = counts.reduce((a, c) => a + c.n, 0);
  if (!total) return null;
  return (
    <section className="card p-5">
      <h2 className="text-[16px] font-semibold">Where attention may be needed</h2>
      <p className="mt-0.5 text-sm text-slate-500">Risk bands across the discharges in this list</p>
      <div className="mt-4 flex h-9 gap-1 overflow-hidden rounded-lg" role="img"
        aria-label={counts.map((c) => `${c.b} ${c.n}`).join(", ")}>
        {counts.filter((c) => c.n).map((c) => (
          <div key={c.b} className={`flex items-center justify-center text-xs font-medium text-white ${BAND_BAR[c.b]}`} style={{ flexGrow: c.n, flexBasis: 0 }}>
            {c.n}
          </div>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-4 text-[13px] text-slate-600">
        {counts.map((c) => (
          <span key={c.b} className="inline-flex items-center gap-1.5"><span className={`h-2 w-2 rounded-full ${BAND_BAR[c.b]}`} />{c.b}, {c.n}</span>
        ))}
      </div>
    </section>
  );
}

export default function WorklistPage() {
  const { me } = useAuth();
  const [params, setParams] = useSearchParams();
  const [siteId, setSiteId] = useState<number | null>(null);
  const [days, setDays] = useState(2);
  const [band, setBand] = useState<BandTab>("all");
  const [review, setReview] = useState<ReviewFilter>("any");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<"score" | "time">("score");
  const [capacityOpen, setCapacityOpen] = useState(false);
  const q = new URLSearchParams({ days: String(days) });
  if (siteId) q.set("site_id", String(siteId));
  const { data, isLoading, error } = useApi<Worklist>(["worklist", siteId, days], `/api/worklist?${q}`, 2500);
  const live = data?.unit.mode === "live";

  const rows = useMemo(() => {
    let r = data?.rows ?? [];
    if (live && band !== "all") r = r.filter((x) => x.band === band);
    if (live) r = r.filter((x) => matchesReview(x.review_status, review));
    const needle = query.trim().toLowerCase();
    if (needle) r = r.filter((x) => x.name.toLowerCase().includes(needle) || x.mrn.toLowerCase().includes(needle));
    const pending = (x: Row) => (x.review_status === "not_reviewed" ? 0 : 1);
    return [...r].sort((a, b) => sort === "score" && live
      ? pending(a) - pending(b) || (b.score ?? -1) - (a.score ?? -1) || b.discharge_hour - a.discharge_hour
      : b.discharge_hour - a.discharge_hour);
  }, [data, band, review, query, sort, live]);

  const selected = Number(params.get("patient")) || rows[0]?.id || null;
  const select = (id: number) => setParams((p) => { p.set("patient", String(id)); return p; }, { replace: true });
  // Pin the first patient once shown, so the panel stays on them after the list re-sorts
  const firstId = rows[0]?.id;
  useEffect(() => {
    if (!params.get("patient") && firstId) select(firstId);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [firstId, params]);
  // The next patient still waiting for review, in the order of the list
  const nextRow = rows.find((r) => r.review_status === "not_reviewed" && r.id !== selected) ?? null;
  const panelRef = useRef<HTMLDivElement>(null);
  useEffect(() => { panelRef.current?.scrollTo({ top: 0 }); }, [selected]);

  if (isLoading) return <Loading />;
  if (error || !data) return <Note tone="danger">{errorText(error)}</Note>;
  const { unit } = data;
  const all = data.rows;
  const today = all.filter((r) => r.today);
  const shownToday = today.filter((r) => r.visible);
  const reviewedToday = shownToday.filter((r) => r.review_status !== "not_reviewed").length;
  const highToday = shownToday.filter((r) => r.band === "High").length;
  const bandCount = (b: string) => all.filter((r) => r.band === b).length;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Discharge overview"
        subtitle={<>{unit.site}, {unit.name}. See which patients with diabetes are going home, review the flagged ones first, and plan the follow-up calls.</>}
        actions={<>
          {!me?.site_id && <SiteSelect value={siteId ?? unit.site_id} onChange={(v) => { setSiteId(v); setParams({}); }} />}
          {data.can_review && (
            <Link to="/worklist/new" className="btn-secondary whitespace-nowrap"><ClipboardPen className="h-4 w-4" aria-hidden />Enter a discharge by hand</Link>
          )}
          <select className="input w-52" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Period">
            <option value={1}>Today</option><option value={2}>Today and yesterday</option><option value={7}>Last 7 days</option><option value={14}>Last 14 days</option>
          </select>
        </>}
      />

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-brand-100 bg-mint-soft px-4 py-3 text-sm">
        <ShieldCheck className="h-5 w-5 shrink-0 text-brand-600" aria-hidden />
        <p className="min-w-0 flex-1 basis-64 text-slate-700">The score ranks patients for review. You decide the follow-up. A Low band does not mean the patient is safe.</p>
        {me?.permissions.includes("about.view") && <Link to="/about" className="font-medium text-brand-700 hover:underline">How the score works</Link>}
      </div>

      {unit.mode === "silent" && (
        <Note icon={EyeOff}><span className="font-medium">{data.silent_text}</span> Each patient is still scored, and the scores are checked against real outcomes before the unit turns them on.</Note>
      )}
      {unit.mode === "paused" && (
        <Note tone="warn" icon={PauseCircle}><span className="font-medium">Score display paused at {hourLabel(unit.paused_at_hour)}.</span> Reason: {unit.pause_reason}. Normal discharge care continues for every patient.</Note>
      )}
      {live && data.over_capacity && (
        <Note tone="warn" icon={TriangleAlert}>{data.flagged_today} patients are in the High band today, above the unit's {unit.follow_up_capacity} follow-up calls a day. Work from the top of the list.</Note>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Discharging today" icon={Users} value={<>{today.length}<span className="ml-1.5 text-sm font-normal text-slate-500">patients</span></>}
          sub={`Adults with diabetes, ${unit.name}`} />
        <Stat label="High band today" icon={TriangleAlert} tone="high"
          value={live ? <>{highToday}<span className="ml-1.5 text-sm font-normal text-risk-high">need attention</span></> : <span className="text-slate-400">Hidden</span>}
          sub={live ? "Ranked highest by the model" : unit.mode === "paused" ? "Scores paused" : "Scores hidden on this unit"} />
        <Stat label="Clinical reviews" icon={ClipboardCheck}
          value={live ? <>{reviewedToday}<span className="ml-1.5 text-sm font-normal text-slate-500">of {shownToday.length} complete</span></> : <span className="text-slate-400">None due</span>}
          sub={live ? (
            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
              <div className="h-full rounded-full bg-brand-500 transition-all" style={{ width: `${shownToday.length ? (reviewedToday / shownToday.length) * 100 : 0}%` }} />
            </div>
          ) : "Reviews start when scores are shown"} />
        <div className="relative">
          <Stat label="Follow-up capacity" tone="mint" icon={Phone}
            value={<>{data.slots_left}<span className="ml-1.5 text-sm font-normal text-slate-500">slots left today</span></>}
            sub={<span className="flex items-center justify-between gap-2"><span>{data.planned_today} of {unit.follow_up_capacity} calls planned</span>
              {data.can_edit_capacity && (
                <button onClick={() => setCapacityOpen(true)} className="btn-ghost -my-1 p-1" aria-label="Change daily call slots" title="Change daily call slots"><Pencil className="h-3.5 w-3.5" /></button>
              )}</span>} />
        </div>
      </div>

      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 xl:grid-cols-[minmax(0,1fr)_360px] 2xl:grid-cols-[minmax(0,1fr)_400px]">
        <div className="space-y-6">
          <section className="card overflow-hidden">
            <div className="space-y-4 px-5 pt-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="flex items-center gap-2 text-[18px] font-semibold">Discharge queue
                    <span className="rounded-md bg-slate-100 px-1.5 py-0.5 text-xs font-medium text-slate-500">{all.length}</span></h2>
                  <p className="mt-0.5 text-sm text-slate-500">
                    {live && sort === "score" ? "Pending reviews first, then by relative score" : "Sorted by discharge time, latest first"}
                    {live && <Tip text={data.score_tooltip} />}
                  </p>
                </div>
                {live && (
                  <div className="flex items-center gap-2">
                    <select className="input w-48" value={review} onChange={(e) => setReview(e.target.value as ReviewFilter)} aria-label="Review status">
                      {REVIEW_FILTERS.map(([k, label]) => (
                        <option key={k} value={k}>{label}{k === "any" ? "" : ` (${all.filter((x) => matchesReview(x.review_status, k)).length})`}</option>
                      ))}
                    </select>
                    <button className="btn-ghost" onClick={() => setSort(sort === "score" ? "time" : "score")} title="Change sort order">
                      <ArrowDownWideNarrow className="h-4 w-4" aria-hidden />{sort === "score" ? "By score" : "By time"}
                    </button>
                  </div>
                )}
              </div>
              {live && (
                <Tabs<BandTab> value={band} onChange={setBand} tabs={[
                  { key: "all", label: "All patients", count: all.length },
                  { key: "High", label: "High", count: bandCount("High") },
                  { key: "Moderate", label: "Moderate", count: bandCount("Moderate") },
                  { key: "Low", label: "Low", count: bandCount("Low") },
                ]} />
              )}
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden />
                <input className="input pl-9" placeholder="Search by name or MRN" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search patients" />
              </div>
            </div>

            {rows.length === 0 ? (
              <div className="p-5"><Empty>{all.length ? "No patients match. Clear the search or change the filters." : "No discharges in this period yet. Patients go home between 08:00 and 20:00."}</Empty></div>
            ) : (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full">
                  <thead className="border-y border-slate-100 bg-slate-50/70">
                    <tr>
                      <th className="th px-3 pl-5">Patient</th>
                      <th className="th px-3">Discharge and stay<Tip text="When the patient left, where they went and how many days they were in hospital." /></th>
                      <th className="th px-3">Risk band{live && <>{" and top reason"}<Tip text="The band is the outcome the model rates most likely: High is readmission within 30 days, Moderate is readmission after 30 days, Low is no readmission. The score only measures the within-30-days outcome, so a Low patient can score higher than a Moderate one. The line below is the factor that moved the score most: an up arrow raises it, a down arrow lowers it. It shows association, not cause." /></>}</th>
                      <th className="th px-3">Review and priority</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {rows.map((r) => {
                      const on = r.id === selected;
                      return (
                        <tr key={r.id} onClick={() => select(r.id)} aria-selected={on}
                          className={`cursor-pointer transition-colors ${on ? "bg-mint-soft/70 shadow-[inset_3px_0_0_#174639]" : "hover:bg-slate-50"}`}>
                          <td className="td px-3 pl-5">
                            <button className="flex items-center gap-3 text-left" aria-label={`Show ${r.name}`} onClick={(e) => { e.stopPropagation(); select(r.id); }}>
                              <span className="hidden 2xl:block"><Avatar initials={r.initials} tone={on ? "mint" : "sage"} /></span>
                              <span className="min-w-0 max-w-[10rem]">
                                <span className="block truncate text-[15px] font-medium text-slate-900">{r.name}</span>
                                <span className="block whitespace-nowrap text-xs text-slate-500">{r.mrn}</span>
                                <span className="block whitespace-nowrap text-xs text-slate-500">{r.age} yrs, {r.sex}</span>
                                {r.manual && <span className="mt-1 block"><HandEntryTag /></span>}
                              </span>
                            </button>
                          </td>
                          <td className="td px-3">
                            <span className="block whitespace-nowrap text-[13px] text-slate-700">{dischargeLabel(r.discharge_hour, data.hour)}</span>
                            <span className={`mt-0.5 block max-w-[9.75rem] text-xs leading-snug line-clamp-2 ${r.disposition === "Not recorded" ? "text-amber-700" : "text-slate-500"}`}
                              title={dischargeLine(r.disposition, r.length_of_stay)}>{dischargeLine(r.disposition, r.length_of_stay)}</span>
                          </td>
                          <td className="td px-3">
                            <span className="block whitespace-nowrap">{r.scored
                              ? <span className="inline-flex items-center gap-2"><BandBadge band={r.band} />{r.score !== null && <span className="text-xs tabular-nums text-slate-500" title="Relative score out of 100">{r.score}</span>}</span>
                              : <span className="text-xs text-amber-700">Not scored</span>}</span>
                            {live && r.visible && <span className="mt-1 block"><ReasonCell text={r.top_reason} /></span>}
                          </td>
                          <td className="td px-3 pr-4">
                            <span className="block"><ReviewCell status={r.review_status} /></span>
                            {r.visible && <span className="mt-0.5 block whitespace-nowrap text-xs">{r.review_status === "reviewed"
                              ? <span className="text-slate-400">No call</span>
                              : <PriorityText priority={r.priority} suggested={r.review_status === "not_reviewed" ? r.suggested_priority : null} />}</span>}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-5 py-3 text-xs text-slate-500">
              <span>Showing {rows.length} of {all.length} patients</span>
            </div>
          </section>
          {live && <CohortBar rows={all} />}
        </div>

        <div ref={panelRef} className="xl:sticky xl:top-0 xl:max-h-[calc(100vh-8.5rem)] xl:overflow-y-auto xl:rounded-2xl">
          {selected ? <PatientPanel id={selected} nowHour={data.hour} slotsLeft={data.slots_left}
            next={live && data.can_review ? (nextRow && { id: nextRow.id, name: nextRow.name }) : undefined}
            onNext={live && data.can_review ? select : undefined} />
            : <section className="card p-6"><Empty>Select a patient to see the discharge summary.</Empty></section>}
        </div>
      </div>
      {capacityOpen && <CapacityEditor unitId={unit.id} value={unit.follow_up_capacity} onClose={() => setCapacityOpen(false)} />}
    </div>
  );
}
