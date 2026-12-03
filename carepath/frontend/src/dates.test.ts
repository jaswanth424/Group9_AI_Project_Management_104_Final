import { describe, expect, it } from "vitest";
import { clockLabel, dayLabel, shortClock, whenLabel } from "./dates";

describe("hospital dates", () => {
  it("counts from Saturday 3 October 2026", () => {
    expect(clockLabel(0)).toBe("Sat 3 Oct 2026, 00:00");
    expect(clockLabel(60 * 24 + 14)).toBe("Wed 2 Dec 2026, 14:00");
    expect(clockLabel(90 * 24)).toBe("Fri 1 Jan 2027, 00:00");
  });
  it("gives short forms", () => {
    expect(shortClock(60 * 24 + 14)).toBe("Wed 2 Dec, 14:00");
    expect(dayLabel(60)).toBe("2 Dec");
  });
  it("says today and yesterday", () => {
    const now = 60 * 24 + 14;
    expect(whenLabel(60 * 24 + 9, now)).toBe("Today, 09:00");
    expect(whenLabel(59 * 24 + 20, now)).toBe("Yesterday, 20:00");
    expect(whenLabel(58 * 24 + 9, now)).toBe("Mon 30 Nov, 09:00");
  });
});

describe("date inputs", () => {
  it("turns a calendar date into a day number and back", async () => {
    const { dayFromIso, isoFromDay } = await import("./dates");
    expect(dayFromIso("2026-10-03")).toBe(0);
    expect(dayFromIso("2026-12-02")).toBe(60);
    expect(dayFromIso("2027-01-01")).toBe(90);
    expect(isoFromDay(60)).toBe("2026-12-02");
    expect(dayFromIso("")).toBeNull();
  });
});
