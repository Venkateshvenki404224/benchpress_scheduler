// Slot grouping and formatting. Slots are UTC ISO strings ("2026-12-10T19:00:00Z").
export interface Slot {
  start: string;
  seats_left?: number;
}

const fmtCache = new Map<string, Intl.DateTimeFormat>();
function dtf(tz: string): Intl.DateTimeFormat {
  let f = fmtCache.get(tz);
  if (!f) {
    f = new Intl.DateTimeFormat("en-CA", {
      timeZone: tz, year: "numeric", month: "2-digit", day: "2-digit",
    });
    fmtCache.set(tz, f);
  }
  return f;
}

export function isValidTimeZone(tz: unknown): tz is string {
  if (typeof tz !== "string" || !tz || tz.length > 64) return false;
  try {
    new Intl.DateTimeFormat("en", { timeZone: tz });
    return true;
  } catch {
    return false;
  }
}

/** YYYY-MM-DD of an instant in a time zone. */
export function localDate(iso: string, tz: string): string {
  const parts = dtf(tz).formatToParts(new Date(iso));
  const get = (t: string) => parts.find((p) => p.type === t)!.value;
  return `${get("year")}-${get("month")}-${get("day")}`;
}

/** Group slots by their local calendar date in `tz`, sorted by time. */
export function groupByLocalDate(slots: Slot[], tz: string): Record<string, Slot[]> {
  const out: Record<string, Slot[]> = {};
  const sorted = [...slots].sort((a, b) => Date.parse(a.start) - Date.parse(b.start));
  for (const s of sorted) {
    if (Number.isNaN(Date.parse(s.start))) continue;
    (out[localDate(s.start, tz)] ||= []).push(s);
  }
  return out;
}

export function formatTime(iso: string, tz: string, hour12 = true): string {
  return new Intl.DateTimeFormat("en", {
    timeZone: tz, hour: "numeric", minute: "2-digit", hour12,
  }).format(new Date(iso));
}
