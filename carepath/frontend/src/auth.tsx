import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useRef, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { api, ApiError, type Me } from "./api";

interface AuthValue {
  me: Me | null;
  loading: boolean;
  can: (...perms: string[]) => boolean;
  refresh: () => Promise<void>;
  /** Call with the user the sign-in endpoint returned. */
  signedIn: (user: Me) => void;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

/** Every query except who is signed in. */
const notMe = { predicate: (q: { queryKey: readonly unknown[] }) => q.queryKey[0] !== "me" };

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const query = useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      try {
        return await api<Me>("/api/auth/me");
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null;
        throw e;
      }
    },
    staleTime: 60_000,
    // The sign-in cookie is shared by every tab, so check who is signed in when the tab comes back
    refetchOnWindowFocus: "always",
  });
  const me = query.data ?? null;
  const id = query.isLoading ? undefined : me?.id ?? null;

  // When the signed-in account changes, drop everything loaded for the last one.
  // A different person lands on the overview, because the last page may not be one of theirs.
  const prev = useRef<number | null | undefined>(undefined);
  const lastUser = useRef<number | null>(null);
  useEffect(() => {
    if (id === undefined) return;
    if (typeof prev.current === "number" && prev.current !== id) {
      void qc.resetQueries(notMe);
    }
    if (id !== null) {
      if (lastUser.current !== null && lastUser.current !== id) navigate("/", { replace: true });
      lastUser.current = id;
    }
    prev.current = id;
  }, [id, qc, navigate]);

  const value: AuthValue = {
    me,
    loading: query.isLoading,
    can: (...perms) => !!me && perms.some((p) => me.permissions.includes(p)),
    refresh: async () => {
      await qc.invalidateQueries({ queryKey: ["me"] });
    },
    signedIn: (user) => {
      qc.setQueryData(["me"], user);
    },
    signOut: async () => {
      await api("/api/auth/logout", { method: "POST" }).catch(() => undefined);
      await qc.cancelQueries(notMe);
      qc.setQueryData(["me"], null);
      navigate("/", { replace: true });
    },
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}
