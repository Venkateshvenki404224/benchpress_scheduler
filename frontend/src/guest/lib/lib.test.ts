// Run: node --test src/guest/lib/   (Node 24+ strips types natively)
import { test } from "node:test";
import assert from "node:assert/strict";
import { groupByLocalDate } from "./time.ts";
import { getAttemptKey, clearAttemptKey, KEY_RE } from "./idempotency.ts";
import { icsBlob, icsFileName } from "./ics.ts";
import { parsePrefill } from "./prefill.ts";

const slot = [{ start: "2026-12-10T19:00:00Z" }];

test("groupByLocalDate uses the invitee zone", () => {
  assert.deepEqual(Object.keys(groupByLocalDate(slot, "Asia/Kolkata")), ["2026-12-11"]);
  assert.deepEqual(Object.keys(groupByLocalDate(slot, "America/New_York")), ["2026-12-10"]);
});

test("idempotency key: stable per attempt, replaced only after clear", () => {
  const store = new Map<string, string>();
  (globalThis as any).sessionStorage = {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
  };
  const a = getAttemptKey("create:x");
  assert.match(a, KEY_RE);
  assert.equal(getAttemptKey("create:x"), a);
  assert.equal(store.size, 1);
  clearAttemptKey("create:x");
  assert.notEqual(getAttemptKey("create:x"), a);
});

test("ics helper", async () => {
  const b = icsBlob("BEGIN:VCALENDAR\r\nEND:VCALENDAR\r\n");
  assert.match(b.type, /^text\/calendar/);
  const n = icsFileName("Intro call!", "bk_" + "a".repeat(24));
  assert.equal(n, "intro-call-bk_" + "a".repeat(24) + ".ics");
  assert.doesNotMatch(icsFileName("x", "A".repeat(43)), /AAAA/);
});

test("prefill reads only the allowed keys", () => {
  const p = parsePrefill(
    "?name=Asha%20Demo&email=asha.demo@example.com&tz=Asia/Kolkata&date=2026-12-11&company=Acme&utm_source=x&evil=1&tz2=no",
    ["company"],
  );
  assert.deepEqual(p, {
    name: "Asha Demo", email: "asha.demo@example.com", tz: "Asia/Kolkata",
    date: "2026-12-11", month: "2026-12", answers: { company: "Acme" },
  });
  const q = parsePrefill("?tz=Not/AZone&email=bad&date=2026-13-01&other=1&utm_source=x");
  assert.deepEqual(q, { answers: {} });
});

import { googleCalendarUrl, outlookCalendarUrl } from "./ics.ts";
const calEv = { title: "Intro & call", start: "2026-12-10T09:30:00Z", end: "2026-12-10T10:00:00Z", location: "https://meet.jit.si/x" };
test("googleCalendarUrl uses UTC basic dates", () => {
  const u = new URL(googleCalendarUrl(calEv));
  assert.equal(u.host, "calendar.google.com");
  assert.equal(u.searchParams.get("dates"), "20261210T093000Z/20261210T100000Z");
  assert.equal(u.searchParams.get("text"), "Intro & call");
});
test("outlookCalendarUrl uses ISO dates", () => {
  const u = new URL(outlookCalendarUrl(calEv));
  assert.equal(u.searchParams.get("startdt"), "2026-12-10T09:30:00.000Z");
  assert.equal(u.searchParams.get("location"), "https://meet.jit.si/x");
});
