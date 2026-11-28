import { describe, expect, it } from "vitest";
import { NAV_ITEMS, visibleNav } from "./nav";

const labels = (perms: string[]) => visibleNav(perms).map((i) => i.label);

describe("visibleNav", () => {
  it("shows the worklist to a clinician and hides the admin console", () => {
    const nurse = labels(["worklist.view", "review.record", "monitoring.view_summary"]);
    expect(nurse).toContain("Worklist");
    expect(nurse).toContain("Monitoring");
    expect(nurse).not.toContain("Admin console");
    expect(nurse).not.toContain("Simulation");
  });

  it("shows only open items with no permissions", () => {
    expect(labels([])).toEqual(["Overview", "About this model"]);
  });

  it("shows the admin console to the system administrator", () => {
    expect(labels(["threshold.change", "sim.control"])).toEqual(
      expect.arrayContaining(["Admin console", "Simulation"]),
    );
  });

  it("has unique paths", () => {
    const paths = NAV_ITEMS.map((i) => i.path);
    expect(new Set(paths).size).toBe(paths.length);
  });
});
