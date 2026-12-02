import { Download, Search } from "lucide-react";
import { useState } from "react";
import { Loading, PageHeader, downloadUrl, hourLabel, useApi } from "../components/ui";

interface Entry {
  id: number; username: string; role: string; action: string; target: string; detail: Record<string, unknown>;
  sim_hour: number; run_number: number; real_time: string;
}

const ACTIONS = ["", "auth", "worklist", "score.view", "patient.view", "review", "concern", "incident", "unit", "threshold",
  "settings", "rules", "sim", "fault", "scenario", "report", "audit", "user", "training"];

export default function AuditPage() {
  const [q, setQ] = useState("");
  const [action, setAction] = useState("");
  const params = new URLSearchParams({ limit: "500" });
  if (q) params.set("q", q);
  if (action) params.set("action", action);
  const { data, isLoading } = useApi<Entry[]>(["audit", q, action], `/api/audit?${params}`, 4000);
  return (
    <div className="max-w-7xl space-y-4">
      <PageHeader title="Audit log" subtitle="Every score view, decision, mode change, pause, configuration change and export, with user, role and time. Read-only. A simulation reset does not clear it."
        actions={<button className="btn-secondary" onClick={() => downloadUrl(`/api/audit?${params}&format=csv`)}><Download className="h-4 w-4" />Export CSV</button>} />
      <div className="flex flex-wrap gap-2">
        <div className="relative">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
          <input className="input w-72 pl-8" placeholder="Search user, action or target" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <select className="input w-48" value={action} onChange={(e) => setAction(e.target.value)} aria-label="Action">
          {ACTIONS.map((a) => <option key={a} value={a}>{a || "All actions"}</option>)}
        </select>
      </div>
      {isLoading || !data ? <Loading /> : (
        <div className="card overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50"><tr><th className="th">Run</th><th className="th">Simulated time</th><th className="th">Real time</th><th className="th">User</th><th className="th">Role</th><th className="th">Action</th><th className="th">Target</th><th className="th">Detail</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {data.map((a) => (
                <tr key={a.id} className="align-top">
                  <td className="td text-xs">{a.run_number}</td>
                  <td className="td whitespace-nowrap text-xs">{hourLabel(a.sim_hour)}</td>
                  <td className="td whitespace-nowrap text-xs text-slate-500">{new Date(a.real_time).toLocaleTimeString()}</td>
                  <td className="td text-xs">{a.username}</td><td className="td text-xs">{a.role}</td>
                  <td className="td font-mono text-xs">{a.action}</td><td className="td text-xs">{a.target}</td>
                  <td className="td max-w-md truncate font-mono text-[11px] text-slate-500" title={JSON.stringify(a.detail)}>{Object.keys(a.detail).length ? JSON.stringify(a.detail) : ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
