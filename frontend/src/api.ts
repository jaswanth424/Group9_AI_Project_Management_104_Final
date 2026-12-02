import { clockLabel } from "./dates";
export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, options: { method?: string; body?: unknown } = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(path, {
      method: options.method ?? "GET",
      credentials: "same-origin",
      headers: options.body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiError(0, "The server could not be reached. Check the connection and try again.");
  }
  if (!res.ok) {
    let message = res.status >= 500 ? "Something went wrong on the server. Try again, and report it if it keeps happening."
      : res.status === 403 ? "Your role does not allow this." : "This could not be done. Check the details and try again.";
    try {
      const data = await res.json();
      if (typeof data.detail === "string") message = data.detail;
      else if (Array.isArray(data.detail) && data.detail.length) {
        // Form checks from the server: name the field in plain words
        const d = data.detail[0];
        const field = String(d.loc?.[d.loc.length - 1] ?? "").replace(/_/g, " ");
        message = field === "reason" ? "Give a reason of at least 3 characters." : `Check ${field || "the form"}: ${String(d.msg ?? "").replace(/^Value error, /, "")}.`;
      }
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, message);
  }
  return res.json() as Promise<T>;
}

export interface Me {
  id: number;
  username: string;
  display_name: string;
  role: string;
  role_label: string;
  site_id: number | null;
  site_name: string | null;
  permissions: string[];
}

export interface SimState {
  hour: number;
  day: number;
  hour_of_day: number;
  week: number;
  playing: boolean;
  speed: number;
  seed: number;
  run_number: number;
}

export interface Status {
  advisory: string;
  model_version: string;
  is_standin: boolean;
  settings_version: number;
  sim: SimState;
  unit: { id: number; name: string; mode: "silent" | "live" | "paused"; site: string; pause_reason: string | null } | null;
}

export interface DemoAccount {
  username: string;
  display_name: string;
  role: string;
  role_label: string;
  site_name: string | null;
}

export interface SiteSummary {
  site_id: number;
  site: string;
  country: string;
  region: string;
  phase: number;
  unit: string;
  mode: string;
  feed_active: boolean;
  discharges: number;
  scored: number;
  shown: number;
  outcomes: number;
  rows_left: number;
}

export function simClock(s: SimState): string {
  return clockLabel(s.hour);
}
