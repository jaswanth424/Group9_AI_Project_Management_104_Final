import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BarChart3,
  ClipboardList,
  FileClock,
  GraduationCap,
  Info,
  PhoneCall,
  LayoutDashboard,
  ScrollText,
  Settings2,
  ShieldAlert,
  Timer,
  Users,
} from "lucide-react";

export interface NavItem {
  path: string;
  label: string;
  icon: LucideIcon;
  section: "Clinical" | "Oversight" | "Administration" | "General";
  /** Any one of these permissions shows the item. Empty means every signed-in user. */
  anyOf: string[];
  /** One line on the overview page saying what the screen is for. */
  blurb?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { path: "/", label: "Overview", icon: LayoutDashboard, section: "General", anyOf: [] },
  { path: "/worklist", label: "Discharge overview", icon: ClipboardList, section: "Clinical", anyOf: ["worklist.view"], blurb: "Today's discharges, the risk band and the review for each patient." },
  { path: "/follow-ups", label: "Follow-up plan", icon: PhoneCall, section: "Clinical", anyOf: ["worklist.view"], blurb: "Calls planned after review, who makes them and what is done." },
  { path: "/training", label: "Training", icon: GraduationCap, section: "Clinical", anyOf: ["training.take"], blurb: "The 10-question check every user passes before seeing scores." },
  { path: "/monitoring", label: "Monitoring", icon: Activity, section: "Oversight", anyOf: ["monitoring.view_full"], blurb: "Model results against targets, drift, data quality and system health." },
  { path: "/fairness", label: "Fairness", icon: Users, section: "Oversight", anyOf: ["monitoring.view_full"], blurb: "Recall and flag rates by age, sex and race." },
  { path: "/incidents", label: "Incidents", icon: ShieldAlert, section: "Oversight", anyOf: ["incidents.view"], blurb: "Concerns, incidents and the score display pause." },
  { path: "/audit", label: "Audit log", icon: ScrollText, section: "Oversight", anyOf: ["audit.view"], blurb: "Every action with user, role and simulated time." },
  { path: "/reports", label: "Reports", icon: BarChart3, section: "Administration", anyOf: ["reports.performance", "reports.usage"], blurb: "Performance and usage reports, as CSV or PDF." },
  { path: "/simulation", label: "Simulation", icon: Timer, section: "Administration", anyOf: ["sim.control"], blurb: "The hospital clock, starting points and fault injection." },
  { path: "/admin", label: "Admin console", icon: Settings2, section: "Administration", anyOf: ["threshold.change", "rules.edit", "users.manage"], blurb: "Decision weight, rules, units, users and load test." },
  { path: "/settings-history", label: "Settings history", icon: FileClock, section: "Administration", anyOf: ["settings_history.view"], blurb: "Every settings version and who made it." },
  { path: "/about", label: "About this model", icon: Info, section: "General", anyOf: ["about.view"], blurb: "What the model does, its results and its limits." },
];

export const SECTIONS: NavItem["section"][] = ["General", "Clinical", "Oversight", "Administration"];

export function visibleNav(permissions: string[]): NavItem[] {
  const have = new Set(permissions);
  return NAV_ITEMS.filter((item) => item.anyOf.length === 0 || item.anyOf.some((p) => have.has(p)));
}

/** Breadcrumb trail for a path, for example ["Clinical", "Discharge overview"]. */
export function crumbs(pathname: string): string[] {
  if (pathname.startsWith("/patients/")) return ["Clinical", "Discharge overview", "Patient record"];
  const item = NAV_ITEMS.find((i) => i.path === pathname);
  if (!item) return [];
  return item.section === "General" ? [item.label] : [item.section, item.label];
}
