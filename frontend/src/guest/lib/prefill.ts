// Prefill from the page URL. Reads name, email, tz, date, month and the
// answers to the event type's question keys; every other parameter is ignored.

function isValidTimeZone(tz: string): boolean {
  if (!tz || tz.length > 64) return false;
  try {
    new Intl.DateTimeFormat("en", { timeZone: tz });
    return true;
  } catch {
    return false;
  }
}

export interface Prefill {
  name?: string;
  email?: string;
  tz?: string;
  date?: string;   // YYYY-MM-DD
  month?: string;  // YYYY-MM
  answers: Record<string, string>;
}

const RESERVED = new Set(["name", "email", "tz", "date", "month"]);
const DATE_RE = /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;
const MONTH_RE = /^\d{4}-(0[1-9]|1[0-2])$/;
const EMAIL_RE = /^[^\s@<>]{1,64}@[^\s@<>]{1,190}\.[^\s@<>]{2,}$/;

function clean(v: string, max: number): string {
  // plain text only: strip control chars (incl. CR/LF) and angle brackets
  return v.replace(/[\u0000-\u001f\u007f<>]/g, "").trim().slice(0, max);
}

/** `questionKeys` are the event type's question keys; only those are read as answers. */
export function parsePrefill(search: string | URLSearchParams, questionKeys: string[] = []): Prefill {
  const q = typeof search === "string" ? new URLSearchParams(search) : search;
  const out: Prefill = { answers: {} };

  const name = clean(q.get("name") ?? "", 100);
  if (name) out.name = name;
  const email = clean(q.get("email") ?? "", 254);
  if (email && EMAIL_RE.test(email)) out.email = email;
  const tz = (q.get("tz") ?? "").trim();
  if (isValidTimeZone(tz)) out.tz = tz;
  const date = (q.get("date") ?? "").trim();
  if (DATE_RE.test(date)) out.date = date;
  const month = (q.get("month") ?? "").trim();
  if (MONTH_RE.test(month)) out.month = month;
  else if (out.date) out.month = out.date.slice(0, 7);

  for (const key of questionKeys) {
    if (RESERVED.has(key) || !/^[A-Za-z0-9_-]{1,64}$/.test(key)) continue;
    const v = clean(q.get(key) ?? "", 1000);
    if (v) out.answers[key] = v;
  }
  return out;
}
