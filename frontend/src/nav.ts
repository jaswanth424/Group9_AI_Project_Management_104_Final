import type { LucideIcon } from "lucide-react";
import {
  Activity,
  BookOpen,
  ClipboardList,
  FileClock,
  FilePen,
  Gauge,
  Globe2,
  GraduationCap,
  Info,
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
  /** Later phases fill these pages. */
  built: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  { path: "/", label: "Overview", icon: LayoutDashboard, section: "General", anyOf: [], built: true },
  { path: "/worklist", label: "Worklist", icon: ClipboardList, section: "Clinical", anyOf: ["worklist.view"], built: false },
  { path: "/training", label: "Training", icon: GraduationCap, section: "Clinical", anyOf: ["training.take"], built: false },
  { path: "/monitoring", label: "Monitoring", icon: Activity, section: "Oversight", anyOf: ["monitoring.view_summary", "monitoring.view_full"], built: false },
  { path: "/fairness", label: "Fairness", icon: Users, section: "Oversight", anyOf: ["monitoring.view_summary", "monitoring.view_full"], built: false },
  { path: "/incidents", label: "Incidents", icon: ShieldAlert, section: "Oversight", anyOf: ["incidents.view"], built: false },
  { path: "/audit", label: "Audit log", icon: ScrollText, section: "Oversight", anyOf: ["audit.view"], built: false },
  { path: "/registry", label: "Model registry", icon: BookOpen, section: "Governance", anyOf: ["registry.view"], built: false },
  { path: "/change-records", label: "Target change records", icon: FilePen, section: "Governance", anyOf: ["cr.view"], built: false },
  { path: "/what-if", label: "What-if explorer", icon: SlidersHorizontal, section: "Governance", anyOf: ["whatif.view"], built: false },
  { path: "/rollout", label: "Global rollout", icon: Globe2, section: "Governance", anyOf: ["rollout.view"], built: false },
  { path: "/analytics", label: "Project analytics", icon: Gauge, section: "Governance", anyOf: ["analytics.view"], built: false },
  { path: "/simulation", label: "Simulation", icon: Timer, section: "Administration", anyOf: ["sim.control", "monitoring.view_full"], built: true },
  { path: "/admin", label: "Admin console", icon: Settings2, section: "Administration", anyOf: ["threshold.change", "rules.edit", "users.manage"], built: false },
  { path: "/settings-history", label: "Settings history", icon: FileClock, section: "Administration", anyOf: ["settings_history.view"], built: false },
  { path: "/about", label: "About this model", icon: Info, section: "General", anyOf: [], built: true },
];

export const SECTIONS: NavItem["section"][] = ["General", "Clinical", "Oversight", "Governance", "Administration"];

export function visibleNav(permissions: string[]): NavItem[] {
  const have = new Set(permissions);
  return NAV_ITEMS.filter((item) => item.anyOf.length === 0 || item.anyOf.some((p) => have.has(p)));
}
