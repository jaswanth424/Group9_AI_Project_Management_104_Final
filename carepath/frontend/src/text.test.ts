import { describe, expect, it } from "vitest";
import { count } from "./text";

describe("count", () => {
  it("uses the single word for one", () => {
    expect(count(1, "early readmission")).toBe("1 early readmission");
    expect(count(1, "outcome")).toBe("1 outcome");
  });
  it("adds s for other numbers", () => {
    expect(count(0, "discharge")).toBe("0 discharges");
    expect(count(612, "discharge")).toBe("612 discharges");
  });
  it("takes a given plural and groups thousands", () => {
    expect(count(2, "patient", "patients")).toBe("2 patients");
    expect(count(1212, "discharge")).toBe("1,212 discharges");
  });
});
