// Helpers for the discharge queue: the review filter and how a few columns read

export type ReviewFilter = "any" | "pending" | "call_planned" | "call_done" | "no_call";

export const REVIEW_FILTERS: [ReviewFilter, string][] = [
  ["any", "All reviews"],
  ["pending", "Waiting for review"],
  ["call_planned", "Call planned"],
  ["call_done", "Call done"],
  ["no_call", "Reviewed, no call"],
];

const STATUS: Record<Exclude<ReviewFilter, "any">, string> = {
  pending: "not_reviewed", call_planned: "follow_up", call_done: "call_done", no_call: "reviewed",
};

export function matchesReview(status: string | null, filter: ReviewFilter): boolean {
  return filter === "any" || status === STATUS[filter];
}

export function splitReason(text: string | null): { text: string; direction: "up" | "down" | null } | null {
  if (!text) return null;
  const m = text.match(/^(.*) \((raises|lowers)\)$/);
  if (!m) return { text, direction: null };
  return { text: m[1], direction: m[2] === "raises" ? "up" : "down" };
}

/** Where the patient went and how long they stayed, as one short line for the queue */
export function dischargeLine(destination: string, days: number | null): string {
  const stay = stayText(days);
  if (destination === "Not recorded") return `Destination not recorded, ${days == null ? "stay not recorded" : `${stay} in hospital`}`;
  const where = destination === "Home" ? "Home" : `To ${destination.toLowerCase()}`;
  return days == null ? where : `${where} after ${stay}`;
}

export function stayText(days: number | null): string {
  if (days == null) return "Not recorded";
  return days === 1 ? "1 day" : `${days} days`;
}
