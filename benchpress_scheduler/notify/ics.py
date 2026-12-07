"""iCalendar (RFC 5545 / RFC 5546) writer for booking mail and the browser download.

Own small writer, no new package (PM-10). Three flavours:

* ``METHOD:REQUEST``  the mailed invitation for an invitee: ORGANIZER and that invitee's ATTENDEE line.
  Same UID for the life of a booking, SEQUENCE rising on every change.
* ``METHOD:CANCEL``   the same UID, ``STATUS:CANCELLED``, a SEQUENCE higher than the invitation.
* ``METHOD:PUBLISH``  the browser download of the guest API (plan §3.2, V-03): no ORGANIZER, no ATTENDEE,
  no email address, so a guest cannot harvest host emails.

No flavour ever carries the manage link (reschedule and cancel). DTSTART and DTEND are UTC. Every text
value is escaped, every control character (CR, LF included) is stripped, every line is folded at 75
octets on a character boundary and ends in CRLF, so an invitee name can never add a line.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

PRODID = "-//Benchpress//Benchpress Scheduler//EN"
UID_SUFFIX = "@benchpress-scheduler"
_CTRL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\u2028\u2029]")
_NEWLINES = re.compile(r"\r\n|\r|\n")
_ADDR = re.compile(r"^[^\s<>\"',;:\\()\[\]]+@[^\s<>\"',;:\\()\[\]]+$")
METHODS = ("REQUEST", "CANCEL", "PUBLISH")


def escape_text(value) -> str:
	"""RFC 5545 §3.3.11 TEXT: escape backslash, semicolon, comma; newlines become the two characters \\n;
	every other control character is dropped."""
	text = _NEWLINES.sub("\n", str(value if value is not None else ""))
	text = _CTRL.sub("", text)
	text = text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
	return text


def _param_value(value) -> str:
	"""A quoted parameter value (CN): no quotes, no control characters, no separators that end a value."""
	text = _CTRL.sub("", _NEWLINES.sub(" ", str(value or "")))
	text = text.replace('"', "'").replace("\\", "")
	return '"' + " ".join(text.split())[:100] + '"'


def clean_address(value) -> str:
	"""A bare mailbox or ''. Anything with a space, quote, comma or control character is refused."""
	addr = str(value or "").strip()
	return addr if len(addr) <= 254 and _ADDR.match(addr) else ""


def fold(line: str) -> str:
	"""Fold one content line at 75 octets (UTF-8), never inside a character; continuation lines start with
	one space. Returns the folded text without the final CRLF."""
	raw = line.encode("utf-8")
	if len(raw) <= 75:
		return line
	parts = []
	limit = 75
	while raw:
		cut = min(limit, len(raw))
		while cut < len(raw) and (raw[cut] & 0xC0) == 0x80:  # do not split a multi-byte character
			cut -= 1
		parts.append(raw[:cut].decode("utf-8"))
		raw = raw[cut:]
		limit = 74
	return "\r\n ".join(parts)


def _utc(value) -> str:
	if isinstance(value, str):
		value = datetime.fromisoformat(value.replace("Z", "+00:00"))
	if value.tzinfo is not None:
		value = value.astimezone(UTC).replace(tzinfo=None)
	return value.strftime("%Y%m%dT%H%M%SZ")


def _url(value) -> str:
	value = str(value or "").strip()
	return value if re.match(r"^https?://[^\s<>\"]+$", value) and len(value) <= 500 else ""


def build(
	*,
	method: str,
	uid: str,
	sequence: int,
	start,
	end,
	summary: str,
	description: str = "",
	location: str = "",
	url: str = "",
	organizer_email: str = "",
	organizer_name: str = "",
	attendee_email: str = "",
	attendee_name: str = "",
	status: str | None = None,
	now=None,
) -> str:
	"""Return one VCALENDAR as text with CRLF line ends. ``start``, ``end`` and ``now`` are naive UTC
	datetimes (or aware ones, converted). PUBLISH ignores every address."""
	if method not in METHODS:
		raise ValueError("method")
	cancel = method == "CANCEL"
	status = "CANCELLED" if cancel else (status or "CONFIRMED")
	uid = _CTRL.sub("", _NEWLINES.sub("", str(uid))).strip() or "unknown" + UID_SUFFIX
	lines = [
		"BEGIN:VCALENDAR",
		"VERSION:2.0",
		f"PRODID:{PRODID}",
		"CALSCALE:GREGORIAN",
		f"METHOD:{method}",
		"BEGIN:VEVENT",
		f"UID:{escape_uid(uid)}",
		f"DTSTAMP:{_utc(now or datetime.now(UTC))}",
		f"SEQUENCE:{max(int(sequence or 0), 0)}",
		f"DTSTART:{_utc(start)}",
		f"DTEND:{_utc(end)}",
		f"SUMMARY:{escape_text(summary)}",
	]
	if description:
		lines.append(f"DESCRIPTION:{escape_text(description)}")
	if location:
		lines.append(f"LOCATION:{escape_text(location)}")
	if _url(url):
		lines.append(f"URL:{_url(url)}")
	if method != "PUBLISH":
		org = clean_address(organizer_email)
		if org:
			lines.append(f"ORGANIZER;CN={_param_value(organizer_name or org)}:mailto:{org}")
		att = clean_address(attendee_email)
		if att:
			lines.append(
				f"ATTENDEE;CN={_param_value(attendee_name or att)};CUTYPE=INDIVIDUAL;ROLE=REQ-PARTICIPANT;"
				f"PARTSTAT={'NEEDS-ACTION' if not cancel else 'DECLINED'};RSVP={'FALSE' if cancel else 'TRUE'}:mailto:{att}"
			)
	lines += [f"STATUS:{status}", "TRANSP:OPAQUE" if not cancel else "TRANSP:TRANSPARENT", "END:VEVENT", "END:VCALENDAR"]
	return "".join(fold(line) + "\r\n" for line in lines)


def escape_uid(uid: str) -> str:
	"""UID is TEXT but we keep it readable: only separators that would end the line or value are removed."""
	return re.sub(r"[\s;,\\]", "", uid)


# --------------------------------------------------------------------------- from a booking


def _booking(booking):
	import frappe

	return frappe.get_doc("Scheduler Booking", booking) if isinstance(booking, str) else booking


def _parts(booking):
	"""Plain facts of a booking for the writer. Imports Frappe lazily so ``build`` stays pure."""
	import frappe

	doc = _booking(booking)
	event = frappe.db.get_value(
		"Scheduler Event Type", doc.event_type, ["title", "location_value"], as_dict=True
	) or {}
	names, organizer = [], None
	for row in doc.hosts or []:
		info = frappe.db.get_value("Scheduler Host", row.host, ["display_name", "user"], as_dict=True) or {}
		names.append(info.get("display_name") or "")
		if organizer is None and row.role in ("Organizer", "Assigned"):
			organizer = info
	if organizer is None and doc.hosts:
		organizer = frappe.db.get_value("Scheduler Host", doc.hosts[0].host, ["display_name", "user"], as_dict=True)
	organizer = organizer or {}
	organizer_email = frappe.db.get_value("User", organizer["user"], "email") if organizer.get("user") else ""
	title = event.get("title") or "Meeting"
	names = [n for n in names if n]
	location = doc.location_text or ""
	if not location and doc.location_type in ("Phone", "In person"):
		location = event.get("location_value") or ""
	if not location and doc.join_url:
		location = doc.join_url
	description = ""
	if doc.join_url:
		description = "Join: " + doc.join_url
	return {
		"doc": doc,
		"uid": doc.ics_uid or ((doc.booking_uid or doc.name) + UID_SUFFIX),
		"summary": f"{title} with {', '.join(names)}" if names else title,
		"location": location,
		"description": description,
		"url": doc.join_url or "",
		"organizer_name": organizer.get("display_name") or "",
		"organizer_email": organizer_email or "",
	}


def _drop_join_link(p: dict, doc) -> None:
	if doc.join_url and p["location"] == doc.join_url:
		p["location"] = ""
	p["description"] = p["url"] = ""


def for_invitee(booking, *, cancel: bool = False, now=None) -> str:
	"""The mailed invitation: METHOD:REQUEST (or CANCEL) with the organiser and this booking's invitee only.

	Every booking has exactly one invitee, so a group session gives each invitee an .ics with the organiser
	and themselves, never the other attendees. No manage link."""
	p = _parts(booking)
	doc = p["doc"]
	if doc.status != "Confirmed":  # R-02: the join link is not the invitee's until the host accepts
		_drop_join_link(p, doc)
	return build(
		method="CANCEL" if cancel else "REQUEST",
		uid=p["uid"],
		sequence=doc.sequence,
		start=doc.start_utc,
		end=doc.end_utc,
		summary=p["summary"],
		description=p["description"],
		location=p["location"],
		url=p["url"],
		organizer_email=p["organizer_email"],
		organizer_name=p["organizer_name"],
		attendee_email=doc.invitee_email,
		attendee_name=doc.invitee_name,
		status="CONFIRMED",
		now=now,
	)


def for_browser(booking, *, now=None) -> str:
	"""The text the guest API returns for the browser download: METHOD:PUBLISH, same UID, no ORGANIZER, no
	ATTENDEE, no email address and no manage link (plan §3.2, V-03). A cancelled booking gets STATUS:CANCELLED."""
	p = _parts(booking)
	doc = p["doc"]
	if doc.status != "Confirmed":  # the join link is not the invitee's until the booking is confirmed
		_drop_join_link(p, doc)
	return build(
		method="PUBLISH",
		uid=p["uid"],
		sequence=doc.sequence,
		start=doc.start_utc,
		end=doc.end_utc,
		summary=p["summary"],
		description=p["description"],
		location=p["location"],
		url=p["url"],
		status="CANCELLED" if doc.status in ("Cancelled", "Declined", "Expired") else "CONFIRMED",
		now=now,
	)
