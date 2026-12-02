/** Hospital dates. The clock counts hours from midnight on Monday 17 August 2026. */
const START = Date.UTC(2026, 7, 17);
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function at(hour: number): Date {
  return new Date(START + hour * 3600_000);
}
const time = (d: Date) => `${String(d.getUTCHours()).padStart(2, "0")}:00`;
const dayMonth = (d: Date) => `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()]}`;

/** "Fri 16 Oct 2026, 14:00" */
export function clockLabel(hour: number): string {
  const d = at(hour);
  return `${DAYS[d.getUTCDay()]} ${dayMonth(d)} ${d.getUTCFullYear()}, ${time(d)}`;
}

/** "Fri 16 Oct, 14:00" */
export function shortClock(hour: number): string {
  const d = at(hour);
  return `${DAYS[d.getUTCDay()]} ${dayMonth(d)}, ${time(d)}`;
}

/** "16 Oct" for a day number. */
export function dayLabel(day: number): string {
  return dayMonth(at(day * 24));
}

/** "Fri 16 Oct" for a day number. */
export function weekdayLabel(day: number): string {
  const d = at(day * 24);
  return `${DAYS[d.getUTCDay()]} ${dayMonth(d)}`;
}

/** "Today, 09:00", "Yesterday, 20:00", otherwise "Wed 14 Oct, 09:00". */
export function whenLabel(hour: number, nowHour: number): string {
  const day = Math.floor(hour / 24);
  const today = Math.floor(nowHour / 24);
  if (day === today) return `Today, ${time(at(hour))}`;
  if (day === today - 1) return `Yesterday, ${time(at(hour))}`;
  return shortClock(hour);
}

/** Day number for a date input value such as "2026-10-16". Empty or invalid gives null. */
export function dayFromIso(iso: string): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!m) return null;
  return Math.round((Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])) - START) / 86_400_000);
}

/** Date input value such as "2026-10-16" for a day number. */
export function isoFromDay(day: number): string {
  return at(day * 24).toISOString().slice(0, 10);
}
