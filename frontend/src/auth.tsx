import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, type ReactNode } from "react";
import { api, ApiError, type Me } from "./api";

interface AuthValue {
  me: Me | null;
  loading: boolean;
  can: (...perms: string[]) => boolean;
  refresh: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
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
  });
  const me = query.data ?? null;
  const value: AuthValue = {
    me,
    loading: query.isLoading,
    can: (...perms) => !!me && perms.some((p) => me.permissions.includes(p)),
    refresh: async () => {
      await qc.invalidateQueries({ queryKey: ["me"] });
    },
    signOut: async () => {
      await api("/api/auth/logout", { method: "POST" }).catch(() => undefined);
      qc.clear();
      await qc.invalidateQueries({ queryKey: ["me"] });
    },
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}
