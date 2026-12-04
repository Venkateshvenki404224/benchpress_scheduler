"""Sample data in the documented shapes (plan §3). The T-06 stubs return these; the real
implementations (T-12 to T-17, T-22) replace the method bodies and keep the shapes.

Everything here is invented and obviously fake (example.com addresses, 'Demo' names)."""

SAMPLE_START = "2026-12-08T05:30:00Z"
SAMPLE_END = "2026-12-08T06:00:00Z"
SAMPLE_UID = "bk_DEMO0001"

SAMPLE_ICS = (
	"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Benchpress//Scheduler//EN\r\nMETHOD:PUBLISH\r\n"
	"BEGIN:VEVENT\r\nUID:bk_DEMO0001@scheduler.example\r\nDTSTAMP:20261204T000000Z\r\n"
	"DTSTART:20261208T053000Z\r\nDTEND:20261208T060000Z\r\nSUMMARY:Intro call (30 min)\r\n"
	"END:VEVENT\r\nEND:VCALENDAR\r\n"
)


def host_card() -> dict:
	return {"display_name": "Demo Host One", "photo": ""}


def public_booking(status: str = "Confirmed") -> dict:
	return {
		"uid": SAMPLE_UID,
		"status": status,
		"event_title": "Intro call (30 min)",
		"kind": "One-on-one",
		"color": "#4361ee",
		"start": SAMPLE_START,
		"end": SAMPLE_END,
		"duration_minutes": 30,
		"invitee_tz": "Asia/Kolkata",
		"hosts": [host_card()],
		"location_type": "Jitsi",
		"location_text": "",
		"join_url": "https://meet.jit.si/benchpress-demo-0001",
		"conference_state": "ready",
		"can_reschedule": True,
		"can_cancel": True,
	}


def booking_row(status: str = "Confirmed") -> dict:
	return {
		"uid": SAMPLE_UID,
		"status": status,
		"event_title": "Intro call (30 min)",
		"color": "#4361ee",
		"kind": "One-on-one",
		"start": SAMPLE_START,
		"end": SAMPLE_END,
		"invitee_name": "Asha Demo",
		"invitee_email": "asha.demo@example.com",
		"hosts": ["Demo Host One"],
		"location_type": "Jitsi",
	}


def booking_detail(status: str = "Confirmed") -> dict:
	return {
		"booking": {
			**booking_row(status),
			"answers": {"company_name": "Demo Co"},
			"location": {"type": "Jitsi", "text": ""},
			"join_url": "https://meet.jit.si/benchpress-demo-0001",
		},
		"history": [{"action": "created", "at": "2026-12-04T05:00:00Z", "by": "Asha Demo"}],
		"integrations": [
			{"kind": "mail", "provider": "smtp", "status": "Queued", "reason": "", "at": "2026-12-04T05:00:01Z"}
		],
	}


def profile() -> dict:
	return {
		"display_name": "Demo Host One",
		"slug": "demo-host-one",
		"photo": "",
		"bio": "Demo host for Benchpress Scheduler.",
		"timezone": "Asia/Kolkata",
		"time_format": "12h",
	}


def schedule() -> dict:
	return {
		"name": "SCH-DEMO-0001",
		"title": "Working hours",
		"timezone": "Asia/Kolkata",
		"is_default": 1,
		"hours": [{"day": d, "start": "09:00", "end": "17:00"} for d in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")],
		"overrides": [{"date": "2026-12-25", "is_unavailable": 1, "start": "", "end": ""}],
	}


def event_type_row() -> dict:
	return {
		"name": "ET-DEMO-0001",
		"title": "Intro call (30 min)",
		"slug": "intro-call",
		"route_key": "h/demo-host-one/intro-call",
		"url": "/book/h/demo-host-one/intro-call",
		"kind": "One-on-one",
		"duration_minutes": 30,
		"color": "#4361ee",
		"is_active": 1,
		"owner_label": "Demo Host One",
	}


def event_type_full() -> dict:
	return {
		**event_type_row(),
		"description": "A short intro call.",
		"location_type": "Jitsi",
		"location_text": "",
		"schedule": "SCH-DEMO-0001",
		"buffer_before_minutes": 0,
		"buffer_after_minutes": 10,
		"minimum_notice_minutes": 240,
		"max_days_ahead": 60,
		"daily_limit": 0,
		"requires_confirmation": 0,
		"is_secret": 0,
		"questions": [
			{"key": "company_name", "label": "Company", "type": "Text", "required": 0, "options": ""}
		],
		"hosts": [],
	}


def team() -> dict:
	return {
		"name": "TEAM-DEMO-0001",
		"title": "Demo Sales",
		"slug": "demo-sales",
		"members": [
			{"host": "HOST-DEMO-0001", "display_name": "Demo Host One", "is_manager": 1, "priority": 1, "weight": 1}
		],
	}


def slots_page(month: str) -> dict:
	days = ("08", "09", "10")
	times = ("04:00:00Z", "04:30:00Z", "05:30:00Z")
	return {
		"month": month,
		"duration_minutes": 30,
		"slots": [{"start": f"{month}-{d}T{t}"} for d in days for t in times],
	}


def settings() -> dict:
	return {
		"week_start": "Monday",
		"time_format": "12h",
		"default_timezone": "Asia/Kolkata",
		"site_name": "Benchpress Scheduler",
		"privacy_url": "",
		"consent_text": "",
		"show_powered_by": 1,
		"embed_allowed_origins": "",
	}


def branding() -> dict:
	return {
		"brand_name": "Benchpress Scheduler",
		"logo": "",
		"primary_color": "#4361ee",
		"footer_text": "",
		"show_powered_by": 1,
	}


def card(provider: str = "google") -> dict:
	return {
		"provider": provider,
		"parts": ["calendar", "meet", "mail"] if provider == "google" else [],
		"state": "not_configured",
		"account_label": "",
		"verified_at": None,
		"reason": "",
		"redirect_uris": [],
		"dc": "",
		"notes": "",
	}
