import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BarChart3,
  BookOpen,
  ClipboardList,
  FileClock,
  FilePen,
  Gauge,
  Globe2,
  GraduationCap,
  Info,
  PhoneCall,
  LayoutDashboard,
  ScrollText,
  Settings2,
  ShieldAlert,
  SlidersHorizontal,
  Timer,
  Users,
} from "lucide-react";

export interface NavItem {
  path: string;
  label: string;
  icon: LucideIcon;
  section: "Clinical" | "Oversight" | "Governance" | "Administration" | "General";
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
  { path: "/monitoring", label: "Monitoring", icon: Activity, section: "Oversight", anyOf: ["monitoring.view_summary", "monitoring.view_full"], blurb: "Model results against targets, drift, data quality and system health." },
  { path: "/fairness", label: "Fairness", icon: Users, section: "Oversight", anyOf: ["monitoring.view_summary", "monitoring.view_full"], blurb: "Recall and flag rates by age, sex and race." },
  { path: "/incidents", label: "Incidents", icon: ShieldAlert, section: "Oversight", anyOf: ["incidents.view"], blurb: "Concerns, incidents and the score display pause." },
  { path: "/audit", label: "Audit log", icon: ScrollText, section: "Oversight", anyOf: ["audit.view"], blurb: "Every action with user, role and simulated time." },
  { path: "/registry", label: "Model registry", icon: BookOpen, section: "Governance", anyOf: ["registry.view"], blurb: "The model version and its validation gate." },
  { path: "/change-records", label: "Target change records", icon: FilePen, section: "Governance", anyOf: ["cr.view"], blurb: "CR-001 and the revised targets, with both sets shown." },
  { path: "/what-if", label: "What-if explorer", icon: SlidersHorizontal, section: "Governance", anyOf: ["whatif.view"], blurb: "What changes if the decision weight moves." },
  { path: "/rollout", label: "Global rollout", icon: Globe2, section: "Governance", anyOf: ["rollout.view"], blurb: "Four sites, readiness and the go-live checklist." },
  { path: "/analytics", label: "Project analytics", icon: Gauge, section: "Governance", anyOf: ["analytics.view"], blurb: "Lab 9 project measures and checkpoints." },
  { path: "/reports", label: "Reports", icon: BarChart3, section: "Administration", anyOf: ["reports.performance", "reports.performance_summary", "reports.usage", "reports.usage_summary"], blurb: "Performance and usage reports, as CSV or PDF." },
  { path: "/simulation", label: "Simulation", icon: Timer, section: "Administration", anyOf: ["sim.control", "monitoring.view_full"], blurb: "The hospital clock, starting points and fault injection." },
  { path: "/admin", label: "Admin console", icon: Settings2, section: "Administration", anyOf: ["threshold.change", "rules.edit", "users.manage"], blurb: "Decision weight, rules, units, users and load test." },
  { path: "/settings-history", label: "Settings history", icon: FileClock, section: "Administration", anyOf: ["settings_history.view"], blurb: "Every settings version and who made it." },
  { path: "/about", label: "About this model", icon: Info, section: "General", anyOf: ["about.view"], blurb: "What the model does, its results and its limits." },
];

export const SECTIONS: NavItem["section"][] = ["General", "Clinical", "Oversight", "Governance", "Administration"];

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
