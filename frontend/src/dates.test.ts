import { describe, expect, it } from "vitest";
import { clockLabel, dayLabel, shortClock, whenLabel } from "./dates";

describe("hospital dates", () => {
  it("counts from Monday 17 August 2026", () => {
    expect(clockLabel(0)).toBe("Mon 17 Aug 2026, 00:00");
    expect(clockLabel(60 * 24 + 14)).toBe("Fri 16 Oct 2026, 14:00");
    expect(clockLabel(137 * 24)).toBe("Fri 1 Jan 2027, 00:00");
  });
  it("gives short forms", () => {
    expect(shortClock(60 * 24 + 14)).toBe("Fri 16 Oct, 14:00");
    expect(dayLabel(60)).toBe("16 Oct");
  });
  it("says today and yesterday", () => {
    const now = 60 * 24 + 14;
    expect(whenLabel(60 * 24 + 9, now)).toBe("Today, 09:00");
    expect(whenLabel(59 * 24 + 20, now)).toBe("Yesterday, 20:00");
    expect(whenLabel(58 * 24 + 9, now)).toBe("Wed 14 Oct, 09:00");
  });
});

describe("date inputs", () => {
  it("turns a calendar date into a day number and back", async () => {
    const { dayFromIso, isoFromDay } = await import("./dates");
    expect(dayFromIso("2026-08-17")).toBe(0);
    expect(dayFromIso("2026-10-16")).toBe(60);
    expect(dayFromIso("2027-01-01")).toBe(137);
    expect(isoFromDay(60)).toBe("2026-10-16");
    expect(dayFromIso("")).toBeNull();
  });
});
