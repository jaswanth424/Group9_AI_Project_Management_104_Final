import { Building2, HeartPulse, LogIn } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api, ApiError, type Me } from "../api";
import { useAuth } from "../auth";

export default function LoginPage() {
  const { signedIn } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      signedIn(await api<Me>("/api/auth/login", { method: "POST", body: { username, password } }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sign-in failed. Check the username and password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-canvas lg:flex-row">
      <aside className="flex flex-col justify-between bg-forest px-8 py-8 text-[#e6efe8] lg:w-[44%] lg:px-14 lg:py-12">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-mint-lime text-forest">
            <HeartPulse className="h-6 w-6" strokeWidth={2.4} aria-hidden />
          </span>
          <span className="leading-tight">
            <span className="block text-lg font-semibold text-white">CarePath</span>
            <span className="block text-xs text-[#a9c2b6]">Diabetes discharges</span>
          </span>
        </div>
        <div className="my-10 max-w-md lg:my-0">
          <h1 className="text-[34px] font-semibold leading-[1.15] tracking-tight text-white lg:text-[42px]">Plan the right follow-up for patients going home.</h1>
          <p className="mt-4 text-[15px] leading-relaxed text-[#c4d6cc]">
            For adults with diabetes leaving hospital. The dashboard ranks who may come back within 30 days and shows
            why, so the discharge team can plan follow-up calls. The nurse decides.
          </p>
        </div>
        <div className="inline-flex items-center gap-2 self-start text-sm text-[#a9c2b6]">
          <Building2 className="h-4 w-4" aria-hidden />Cedar Valley Hospital
        </div>
      </aside>

      <main className="flex flex-1 items-start justify-center px-6 py-10 lg:items-center lg:px-12">
        <div className="w-full max-w-md">
          <form onSubmit={(e) => void submit(e)} className="card space-y-4 p-6">
            <div>
              <h2 className="text-[22px] font-semibold text-slate-900">Sign in</h2>
              <p className="mt-1 text-sm text-slate-500">Use your hospital username and password.</p>
            </div>
            <div className="space-y-3">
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
