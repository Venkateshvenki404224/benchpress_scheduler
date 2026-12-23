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

// T-51 (finish review, booking 5): one spelling of time across the product. The mails write "9:00 am" and "09:00"
// (notify/mail.py _fmt_time), so the guest pages do too: the day period in lower case, a no-break space before it so
// a time never wraps, and two-digit hours on the 24 hour clock.
const timeFmtCache = new Map<string, Intl.DateTimeFormat>();
// `locale` is the page language on a page that is not English (pageLocale()); its day period is left as Intl writes it.
export function formatTime(iso: string, tz: string, hour12 = true, locale?: string): string {
  const key = `${locale || ""}|${tz}|${hour12 ? 12 : 24}`;
  let f = timeFmtCache.get(key);
  if (!f) {
    f = new Intl.DateTimeFormat(locale || "en", {
      timeZone: tz, hour: hour12 ? "numeric" : "2-digit", minute: "2-digit", hourCycle: hour12 ? "h12" : "h23",
    });
    timeFmtCache.set(key, f);
  }
  return f
    .formatToParts(new Date(iso))
    .map((p) => (p.type === "dayPeriod" && !locale ? p.value.toLowerCase() : p.type === "literal" && /^\s+$/.test(p.value) ? "\u00a0" : p.value))
    .join("");
}
