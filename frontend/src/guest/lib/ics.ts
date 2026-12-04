// Browser .ics download from the server's `ics` string (METHOD:PUBLISH, no addresses).
export function icsBlob(ics: string): Blob {
  return new Blob([ics], { type: "text/calendar;charset=utf-8" });
}

/** File name with no token: only a slug of the title, plus the public booking uid when given. */
export function icsFileName(title = "", bookingUid = ""): string {
  const slug = title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 40);
  const uid = /^bk_[0-9a-f]{24}$/.test(bookingUid) ? bookingUid : "";
  return [slug || "booking", uid].filter(Boolean).join("-") + ".ics";
}

export function downloadIcs(ics: string, title = "", bookingUid = ""): string {
  const name = icsFileName(title, bookingUid);
  const url = URL.createObjectURL(icsBlob(ics));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.rel = "noopener";
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
  return name;
}

export interface CalendarEvent {
  title: string;
  start: string; // UTC ISO
  end: string; // UTC ISO
  details?: string;
  location?: string;
}

function basic(iso: string): string {
  return new Date(iso).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
}

/** Link that opens Google Calendar's "new event" form. Plain data only: no host address, no token. */
export function googleCalendarUrl(ev: CalendarEvent): string {
  const q = new URLSearchParams({ action: "TEMPLATE", text: ev.title, dates: `${basic(ev.start)}/${basic(ev.end)}` });
  if (ev.details) q.set("details", ev.details);
  if (ev.location) q.set("location", ev.location);
  return "https://calendar.google.com/calendar/render?" + q.toString();
}

/** Link that opens Outlook on the web's "new event" form. */
export function outlookCalendarUrl(ev: CalendarEvent): string {
  const q = new URLSearchParams({
    path: "/calendar/action/compose",
    rrv: "addevent",
    subject: ev.title,
    startdt: new Date(ev.start).toISOString(),
    enddt: new Date(ev.end).toISOString(),
  });
  if (ev.details) q.set("body", ev.details);
  if (ev.location) q.set("location", ev.location);
  return "https://outlook.live.com/calendar/0/deeplink/compose?" + q.toString();
}
