// One idempotency key per booking attempt, kept in sessionStorage so a retry
// after a dropped response or a reload sends the same key. Replaced only
// after a success (call clearAttemptKey).
const PREFIX = "bps:idem:";
export const KEY_RE = /^[A-Za-z0-9_-]{16,64}$/;

function makeKey(): string {
  const bytes = new Uint8Array(24);
  crypto.getRandomValues(bytes);
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  // base64url, 32 chars
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function store(): Storage | null {
  try {
    return globalThis.sessionStorage ?? null;
  } catch {
    return null;
  }
}

const memory = new Map<string, string>();

/** `scope` separates attempts, e.g. "create:<event_ref>" or "reschedule:<booking_uid>". */
export function getAttemptKey(scope: string): string {
  const name = PREFIX + scope;
  const s = store();
  const existing = s ? s.getItem(name) : memory.get(name);
  if (existing && KEY_RE.test(existing)) return existing;
  const key = makeKey();
  if (s) {
    try { s.setItem(name, key); } catch { memory.set(name, key); }
  } else {
    memory.set(name, key);
  }
  return key;
}

/** Call after a successful create/reschedule so the next attempt gets a new key. */
export function clearAttemptKey(scope: string): void {
  const name = PREFIX + scope;
  memory.delete(name);
  try { store()?.removeItem(name); } catch { /* ignore */ }
}
