import { ArrowDownWideNarrow, EyeOff, PauseCircle } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { ModeBadge } from "../components/Layout";
import { BandBadge, Empty, Loading, Note, PageHeader, SiteSelect, Tip, hourLabel, useApi } from "../components/ui";

interface Row {
  id: number; name: string; mrn: string; discharge_hour: number; age: string; sex: string;
  length_of_stay: number; disposition: string; scored: boolean; visible: boolean; band: string | null;
  score: number | null; top_reason: string | null; review_status: string | null;
}
interface Worklist {
  unit: { id: number; name: string; mode: string; site: string; site_id: number; follow_up_capacity: number;
    pause_reason: string | null; paused_at_hour: number | null };
  hour: number; rows: Row[]; flag_note: string; silent_text: string; score_tooltip: string;
  flagged_today: number; over_capacity: boolean; can_review: boolean;
}

const STATUS_TEXT: Record<string, string> = { not_reviewed: "Not reviewed", reviewed: "Reviewed", follow_up: "Follow-up arranged" };

export default function WorklistPage() {
  const { me } = useAuth();
  const nav = useNavigate();
  const [siteId, setSiteId] = useState<number | null>(null);
  const [days, setDays] = useState(2);
  const [band, setBand] = useState("all");
  const [status, setStatus] = useState("all");
  const [sort, setSort] = useState<"score" | "time">("score");
  const q = new URLSearchParams({ days: String(days) });
  if (siteId) q.set("site_id", String(siteId));
  const { data, isLoading, error } = useApi<Worklist>(["worklist", siteId, days], `/api/worklist?${q}`, 2000);

  const rows = useMemo(() => {
    let r = data?.rows ?? [];
    if (band !== "all") r = r.filter((x) => x.band === band);
    if (status !== "all") r = r.filter((x) => x.review_status === status);
    return [...r].sort((a, b) => sort === "score" ? (b.score ?? -1) - (a.score ?? -1) || b.discharge_hour - a.discharge_hour
      : b.discharge_hour - a.discharge_hour);
  }, [data, band, status, sort]);

  if (isLoading) return <Loading />;
  if (error || !data) return <Note tone="danger">{String(error)}</Note>;
  const { unit } = data;
  const live = unit.mode === "live";
  return (
    <div className="max-w-7xl space-y-4">
      <PageHeader
        title="Discharge worklist"
        subtitle={<span className="inline-flex items-center gap-2">{unit.site}, {unit.name} <ModeBadge mode={unit.mode} /></span>}
        actions={!me?.site_id && <SiteSelect value={siteId ?? unit.site_id} onChange={setSiteId} />}
      />

      {unit.mode === "silent" && (
        <Note><span className="inline-flex items-center gap-1.5 font-medium"><EyeOff className="h-4 w-4" />{data.silent_text}</span> Patients are listed so the workflow can be practised. Normal discharge care applies to everyone.</Note>
      )}
      {unit.mode === "paused" && (
        <Note tone="warn"><span className="inline-flex items-center gap-1.5 font-medium"><PauseCircle className="h-4 w-4" />Score display paused at {hourLabel(unit.paused_at_hour)}.</span> Reason: {unit.pause_reason}. Normal discharge care continues for every patient.</Note>
      )}
      {live && <Note>{data.flag_note}</Note>}
      {live && data.over_capacity && (
        <Note tone="warn">{data.flagged_today} patients are flagged today, above the unit's follow-up capacity of {unit.follow_up_capacity}. Work from the top of the list, which is sorted by relative score.</Note>
      )}

      <div className="card">
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-4 py-3 text-sm">
          <select className="input w-40" value={days} onChange={(e) => setDays(Number(e.target.value))} aria-label="Period">
            <option value={1}>Today</option><option value={2}>Today and yesterday</option><option value={7}>Last 7 days</option><option value={14}>Last 14 days</option>
          </select>
          <select className="input w-40" value={band} onChange={(e) => setBand(e.target.value)} disabled={!live} aria-label="Risk band">
            <option value="all">All bands</option><option>High</option><option>Moderate</option><option>Low</option>
          </select>
          <select className="input w-48" value={status} onChange={(e) => setStatus(e.target.value)} disabled={!live} aria-label="Review status">
            <option value="all">Any review status</option><option value="not_reviewed">Not reviewed</option>
            <option value="reviewed">Reviewed</option><option value="follow_up">Follow-up arranged</option>
          </select>
          <button className="btn-secondary" onClick={() => setSort(sort === "score" ? "time" : "score")}>
            <ArrowDownWideNarrow className="h-4 w-4" /> Sorted by {sort === "score" ? "relative score" : "discharge time"}
          </button>
          <span className="ml-auto text-xs text-slate-500">{rows.length} patients</span>
        </div>
        {rows.length === 0 ? <div className="p-4"><Empty>No discharges in this period yet. Run the simulation clock to see patients.</Empty></div> : (
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-slate-50">
                <tr>
                  <th className="th">Patient</th><th className="th">Discharge</th><th className="th">Age</th><th className="th">Sex</th>
                  <th className="th text-right">Stay</th><th className="th">Discharge to</th><th className="th">Band</th>
                  <th className="th text-right">Score <Tip text={data.score_tooltip} /></th><th className="th">Main factor</th><th className="th">Review</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {rows.map((r) => (
                  <tr key={r.id} className="cursor-pointer hover:bg-brand-50/50" onClick={() => nav(`/patients/${r.id}`)}>
                    <td className="td"><div className="font-medium text-slate-900">{r.name}</div><div className="font-mono text-xs text-slate-500">{r.mrn}</div></td>
                    <td className="td whitespace-nowrap text-xs">{hourLabel(r.discharge_hour)}</td>
                    <td className="td">{r.age}</td><td className="td">{r.sex}</td>
                    <td className="td text-right tabular-nums">{r.length_of_stay} d</td>
                    <td className="td text-xs">{r.disposition}</td>
                    <td className="td">{r.scored ? <BandBadge band={r.band} /> : <span className="text-xs text-amber-700">Not scored</span>}</td>
                    <td className="td text-right tabular-nums">{r.score ?? "–"}</td>
                    <td className="td max-w-xs truncate text-xs text-slate-600" title={r.top_reason ?? ""}>{r.top_reason ?? "–"}</td>
                    <td className="td text-xs">{r.review_status ? STATUS_TEXT[r.review_status] : "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      <p className="text-xs text-slate-500">Advisory only. Clinical judgement decides. Names and MRNs are fictional.</p>
    </div>
  );
}
