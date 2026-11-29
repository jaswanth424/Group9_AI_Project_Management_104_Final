import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowRight, HeartPulse, LogIn } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, ApiError, type DemoAccount } from "../api";
import { useAuth } from "../auth";

const GROUPS: { title: string; roles: string[] }[] = [
  { title: "On the ward", roles: ["nurse", "physician", "case_manager", "clinical_lead"] },
  { title: "Model and oversight", roles: ["data_scientist", "mlops", "privacy_officer"] },
  { title: "Project and system", roles: ["pm_sponsor", "sys_admin"] },
];

function initials(name: string) {
  return name.replace("Dr. ", "").split(" ").slice(0, 2).map((p) => p[0]).join("").toUpperCase();
}

export default function LoginPage() {
  const { refresh } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const demo = useQuery({
    queryKey: ["demo-accounts"],
    queryFn: () => api<DemoAccount[]>("/api/auth/demo-accounts").catch(() => [] as DemoAccount[]),
  });

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError(null);
    try {
      await action();
      await refresh();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Sign-in failed. Check the username and password.");
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void run(() => api("/api/auth/login", { method: "POST", body: { username, password } }));
  }

  const accounts = demo.data ?? [];
  return (
    <div className="flex min-h-screen flex-col bg-canvas lg:flex-row">
      <aside className="flex flex-col justify-between bg-forest px-8 py-8 text-[#e6efe8] lg:w-[44%] lg:px-14 lg:py-12">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-mint-lime text-forest">
            <HeartPulse className="h-6 w-6" strokeWidth={2.4} aria-hidden />
          </span>
          <span className="leading-tight">
            <span className="block text-lg font-semibold text-white">Readmission Risk</span>
            <span className="block text-xs text-[#a9c2b6]">Discharge dashboard</span>
          </span>
        </div>
        <div className="my-10 max-w-md lg:my-0">
          <h1 className="text-[34px] font-semibold leading-[1.15] tracking-tight text-white lg:text-[42px]">Plan the right follow-up for patients going home.</h1>
          <p className="mt-4 text-[15px] leading-relaxed text-[#c4d6cc]">
            A simulation of the Group 9 early readmission dashboard for adults with diabetes at Cedar Valley Hospital.
            The model ranks who may be readmitted within 30 days and shows why. A clinician makes every decision.
          </p>
        </div>
        <div role="note" className="inline-flex items-center gap-2 self-start rounded-lg bg-risk-high-bg px-3 py-2 text-sm font-medium text-risk-high">
          <AlertTriangle className="h-4 w-4" aria-hidden />Simulation only. Not for clinical use.
        </div>
      </aside>

      <main className="flex flex-1 items-start justify-center px-6 py-10 lg:items-center lg:px-12">
        <div className="w-full max-w-xl">
          {accounts.length > 0 && (
            <section>
              <h2 className="text-[22px] font-semibold text-slate-900">Choose a demo account</h2>
              <p className="mt-1 text-sm text-slate-500">One click signs in. Each role sees different screens. All people and patients are fictional.</p>
              <div className="mt-6 space-y-5">
                {GROUPS.map((g) => {
                  const list = accounts.filter((a) => g.roles.includes(a.role));
                  if (!list.length) return null;
                  return (
                    <div key={g.title}>
                      <div className="mb-2 text-[13px] text-slate-500">{g.title}</div>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {list.map((a) => (
                          <button key={a.username} disabled={busy}
                            onClick={() => void run(() => api("/api/auth/quick-signin", { method: "POST", body: { username: a.username } }))}
                            className="group flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-left transition-colors hover:border-brand-300 hover:bg-mint-soft disabled:opacity-60">
                            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-xs font-semibold text-slate-600 group-hover:bg-white">{initials(a.display_name)}</span>
                            <span className="min-w-0 flex-1 leading-tight">
                              <span className="block truncate text-sm font-medium text-slate-900">{a.display_name}</span>
                              <span className="block truncate text-xs text-slate-500">{a.role_label}{a.site_name ? `, ${a.site_name}` : ""}</span>
                            </span>
                            <ArrowRight className="h-4 w-4 text-slate-300 group-hover:text-brand-600" aria-hidden />
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          <form onSubmit={submit} className={`card space-y-4 p-6 ${accounts.length ? "mt-8" : ""}`}>
            <div>
              <h2 className="text-[16px] font-semibold">Sign in with a password</h2>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="username">Username</label>
                <input id="username" className="input" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
              </div>
              <div>
                <label className="label" htmlFor="password">Password</label>
                <input id="password" type="password" className="input" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
              </div>
            </div>
            {error && <p className="text-sm text-red-700">{error}</p>}
            <button className="btn-primary w-full py-2.5" disabled={busy || !username || !password}>
              <LogIn className="h-4 w-4" aria-hidden />Sign in
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}
