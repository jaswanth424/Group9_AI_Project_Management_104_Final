import { Download, Search } from "lucide-react";
import { useState } from "react";
import { Loading, PageHeader, downloadUrl, hourLabel, useApi } from "../components/ui";
import { weekdayLabel } from "../dates";

interface Entry {
  id: number; username: string; who: string; role_label: string; action: string; text: string;
  sim_hour: number;
}
interface Group { key: string; label: string }

export default function AuditPage() {
  const [q, setQ] = useState("");
  const [group, setGroup] = useState("");
  const params = new URLSearchParams({ limit: "500" });
  if (q) params.set("q", q);
  if (group) params.set("group", group);
  const { data, isLoading } = useApi<Entry[]>(["audit", q, group], `/api/audit?${params}`, 4000);
  const { data: groups } = useApi<Group[]>(["audit-groups"], "/api/audit/groups");
  // The export has every entry from every run, not just what is on screen
  const csvParams = new URLSearchParams({ run: "all", limit: "5000" });
  return (
    <div className="space-y-4">
      <PageHeader title="Audit log"
        subtitle="Every sign-in, record opened, review, call, concern, score change, settings change and export, with who did it and when. Entries cannot be edited or deleted."
        actions={<button className="btn-secondary" onClick={() => downloadUrl(`/api/audit?${csvParams}&format=csv`)}><Download className="h-4 w-4" aria-hidden />Export CSV</button>} />
      <div className="flex flex-wrap gap-2">
        <div className="relative min-w-0 flex-1 sm:max-w-sm">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" aria-hidden />
          <input className="input w-full pl-8" placeholder="Search by person, patient or action" value={q}
            onChange={(e) => setQ(e.target.value)} aria-label="Search the audit log" />
        </div>
        <select className="input w-full sm:w-64" value={group} onChange={(e) => setGroup(e.target.value)} aria-label="Type of activity">
          <option value="">All activity</option>
          {groups?.map((g) => <option key={g.key} value={g.key}>{g.label}</option>)}
        </select>
      </div>
      {isLoading || !data ? <Loading /> : (
        <div className="card overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50"><tr><th className="th w-44">Time</th><th className="th w-52">Who</th><th className="th">What happened</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.map((a) => (
                <tr key={a.id} className="align-top">
                  <td className="td whitespace-nowrap text-sm tabular-nums text-slate-600">{hourLabel(a.sim_hour)}</td>
                  <td className="td">
                    <div className="text-sm font-medium text-slate-900">{a.who}</div>
                    <div className="text-xs text-slate-500">{a.role_label}</div>
                  </td>
                  <td className="td text-sm text-slate-700">{a.text}</td>
                </tr>
              ))}
              {data.length === 0 && (
                <tr><td colSpan={3} className="td py-8 text-center text-sm text-slate-500">No activity matches this search.</td></tr>
              )}
            </tbody>
          </table>
          <p className="border-t border-slate-100 px-4 py-2.5 text-xs text-slate-500">
            Showing the latest {data.length.toLocaleString("en-US")} entries since {weekdayLabel(0)}. The CSV export has every entry.
          </p>
        </div>
      )}
    </div>
  );
}
