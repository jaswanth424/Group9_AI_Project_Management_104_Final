import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, HeartPulse, LogIn } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, ApiError, type DemoAccount } from "../api";
import { useAuth } from "../auth";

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
      setError(e instanceof ApiError ? e.message : "Sign-in failed");
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void run(() => api("/api/auth/login", { method: "POST", body: { username, password } }));
  }

  return (
    <div className="min-h-screen">
      <div className="flex items-center justify-center gap-2 bg-red-50 px-4 py-1 text-xs font-semibold text-red-800">
        <AlertTriangle className="h-3.5 w-3.5" aria-hidden />
        Simulation only. Not for clinical use.
      </div>
      <div className="mx-auto grid max-w-5xl gap-8 px-6 py-12 md:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
        <div>
          <div className="mb-6 flex items-center gap-3">
            <HeartPulse className="h-9 w-9 text-brand-600" aria-hidden />
            <div>
              <h1 className="text-2xl font-semibold">Readmission Risk Dashboard</h1>
              <p className="text-sm text-slate-500">Cedar Valley Hospital, simulated pilot</p>
            </div>
          </div>
          <p className="mb-6 text-sm leading-relaxed text-slate-600">
            Flags adult patients with diabetes who may be readmitted within 30 days of discharge, so staff can plan
            extra follow-up. The score is advice only. A clinician makes every decision.
          </p>
          <form onSubmit={submit} className="card space-y-4 p-6">
            <div>
              <label className="label" htmlFor="username">Username</label>
              <input id="username" className="input" autoComplete="username" value={username}
                onChange={(e) => setUsername(e.target.value)} />
            </div>
            <div>
              <label className="label" htmlFor="password">Password</label>
              <input id="password" type="password" className="input" autoComplete="current-password" value={password}
                onChange={(e) => setPassword(e.target.value)} />
            </div>
            {error && <p className="text-sm text-red-700">{error}</p>}
            <button className="btn-primary w-full justify-center py-2" disabled={busy || !username || !password}>
              <LogIn className="h-4 w-4" aria-hidden />
              Sign in
            </button>
          </form>
        </div>

        {demo.data && demo.data.length > 0 && (
          <div className="card p-6">
            <h2 className="text-sm font-semibold">Demo accounts</h2>
            <p className="mb-4 text-xs text-slate-500">
              One click signs in as that person. Each role sees different screens. All names are fictional.
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              {demo.data.map((a) => (
                <button
                  key={a.username}
                  disabled={busy}
                  onClick={() =>
                    void run(() => api("/api/auth/quick-signin", { method: "POST", body: { username: a.username } }))
                  }
                  className="rounded-md border border-slate-200 px-3 py-2 text-left hover:border-brand-500 hover:bg-brand-50"
                >
                  <div className="text-sm font-medium">{a.role_label}</div>
                  <div className="text-xs text-slate-500">
                    {a.display_name}
                    {a.site_name ? `, ${a.site_name}` : ""}
                  </div>
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
