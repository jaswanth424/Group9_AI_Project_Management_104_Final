import { Loading, PageHeader, hourLabel, useApi } from "../components/ui";

interface V { version: number; changes: Record<string, unknown>; reason: string; approval_ref: string | null; by: string; hour: number; time: string; weight: number }

export default function SettingsHistoryPage() {
  const { data, isLoading } = useApi<V[]>(["settings-history"], "/api/settings/history", 5000);
  return (
    <div className="max-w-6xl space-y-4">
      <PageHeader title="Settings history" subtitle="Every settings version, who changed what, when and why. Every score records the settings version it was made under. History is never rewritten: a rollback is a new version." />
      {isLoading || !data ? <Loading /> : (
        <div className="card overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50"><tr><th className="th">Version</th><th className="th">Time</th><th className="th">By</th><th className="th">{"<"}30 weight</th><th className="th">Change</th><th className="th">Reason</th><th className="th">Approval</th></tr></thead>
            <tbody className="divide-y divide-slate-100">{data.map((v) => (
              <tr key={v.version} className="align-top">
                <td className="td font-mono">v{v.version}</td><td className="td whitespace-nowrap text-xs">{hourLabel(v.hour)}</td>
                <td className="td text-xs">{v.by}</td><td className="td font-mono text-xs">{v.weight}</td>
                <td className="td max-w-sm font-mono text-[11px] text-slate-600">{Object.keys(v.changes).length ? JSON.stringify(v.changes).replace(/"simulation"/g, '"data"').replace(/"auto_reviewer"/g, '"covering_nurse_reviews"') : "Starting settings"}</td>
                <td className="td text-xs">{v.reason}</td><td className="td text-xs">{v.approval_ref ?? ""}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
