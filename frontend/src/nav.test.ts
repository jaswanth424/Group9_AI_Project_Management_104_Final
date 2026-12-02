import { describe, expect, it } from "vitest";
import { NAV_ITEMS, crumbs, visibleNav } from "./nav";

const labels = (perms: string[]) => visibleNav(perms).map((i) => i.label);

describe("visibleNav", () => {
  it("shows the worklist to a clinician and hides the admin console", () => {
    const nurse = labels(["worklist.view", "review.record", "concern.report"]);
    expect(nurse).toContain("Discharge overview");
    expect(nurse).toContain("Follow-up plan");
    expect(nurse).not.toContain("Monitoring");
    expect(nurse).not.toContain("Fairness");
    expect(nurse).not.toContain("Admin console");
    expect(nurse).not.toContain("Simulation");
    expect(nurse).not.toContain("About this model");
  });

  it("shows only the overview with no permissions", () => {
    expect(labels([])).toEqual(["Overview"]);
    expect(labels(["about.view"])).toContain("About this model");
  });

  it("shows the admin console to the system administrator", () => {
    const admin = labels(["threshold.change", "sim.control"]);
    expect(admin).toContain("Admin console");
    expect(admin).not.toContain("Simulation");
  });

  it("builds breadcrumbs", () => {
    expect(crumbs("/worklist")).toEqual(["Clinical", "Discharge overview"]);
    expect(crumbs("/patients/12")).toEqual(["Clinical", "Discharge overview", "Patient record"]);
    expect(crumbs("/worklist/new")).toEqual(["Clinical", "Discharge overview", "Enter a discharge"]);
    expect(crumbs("/")).toEqual(["Overview"]);
  });

  it("has unique paths", () => {
    const paths = NAV_ITEMS.map((i) => i.path);
    expect(new Set(paths).size).toBe(paths.length);
  });
});
