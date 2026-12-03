import { Loading, PageHeader, hourLabel, useApi } from "../components/ui";

interface V { version: number; changes: Record<string, unknown>; lines: string[]; reason: string; approval_ref: string | null; by: string; hour: number; time: string; weight: number }

export default function SettingsHistoryPage() {
  const { data, isLoading } = useApi<V[]>(["settings-history"], "/api/settings/history", 5000);
  return (
    <div className="space-y-4">
      <PageHeader title="Settings history" subtitle="Every settings version, who changed what, when and why. Every score records the settings version it was made under. History is never rewritten: a rollback is a new version." />
      {isLoading || !data ? <Loading /> : (
        <div className="card overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50"><tr><th className="th">Version</th><th className="th">Time</th><th className="th">By</th><th className="th">Decision weight</th><th className="th">Change</th><th className="th">Reason</th><th className="th">Approval</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{data.map((v) => (
              <tr key={v.version} className="align-top">
                <td className="td text-sm tabular-nums">{v.version}</td><td className="td whitespace-nowrap text-sm text-slate-600">{hourLabel(v.hour)}</td>
                <td className="td text-sm">{v.by}</td><td className="td text-sm tabular-nums">{v.weight}</td>
                <td className="td max-w-md text-sm text-slate-700">{v.lines.map((l) => <div key={l}>{l}</div>)}</td>
                <td className="td text-sm text-slate-700">{v.reason}</td><td className="td text-xs">{v.approval_ref ?? ""}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
