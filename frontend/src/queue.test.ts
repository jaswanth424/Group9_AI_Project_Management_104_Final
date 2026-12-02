import { describe, expect, it } from "vitest";
import { dischargeLine, matchesReview, splitReason, stayText } from "./queue";

describe("review status filter", () => {
  it("keeps every row for all reviews", () => {
    expect(matchesReview(null, "any")).toBe(true);
    expect(matchesReview("reviewed", "any")).toBe(true);
  });
  it("maps each filter to one status", () => {
    expect(matchesReview("not_reviewed", "pending")).toBe(true);
    expect(matchesReview("follow_up", "call_planned")).toBe(true);
    expect(matchesReview("call_done", "call_done")).toBe(true);
    expect(matchesReview("reviewed", "no_call")).toBe(true);
    expect(matchesReview("reviewed", "pending")).toBe(false);
    expect(matchesReview("follow_up", "call_done")).toBe(false);
  });
  it("drops rows whose scores are not shown", () => {
    expect(matchesReview(null, "pending")).toBe(false);
  });
});

describe("top reason", () => {
  it("splits the direction off the reason", () => {
    expect(splitReason("12 days in hospital (raises)")).toEqual({ text: "12 days in hospital", direction: "up" });
    expect(splitReason("Main diagnosis: Respiratory system (lowers)")).toEqual({ text: "Main diagnosis: Respiratory system", direction: "down" });
  });
  it("leaves other text alone", () => {
    expect(splitReason("Insulin changed")).toEqual({ text: "Insulin changed", direction: null });
    expect(splitReason(null)).toBeNull();
  });
});

describe("length of stay", () => {
  it("reads in days", () => {
    expect(stayText(1)).toBe("1 day");
    expect(stayText(4)).toBe("4 days");
    expect(stayText(null)).toBe("Not recorded");
  });
});

describe("where the patient went", () => {
  it("joins the destination and the stay", () => {
    expect(dischargeLine("Home", 4)).toBe("Home after 4 days");
    expect(dischargeLine("Another care facility", 1)).toBe("To another care facility after 1 day");
    expect(dischargeLine("Hospice", 3)).toBe("To hospice after 3 days");
    expect(dischargeLine("Not recorded", 5)).toBe("Destination not recorded, 5 days in hospital");
  });
});
