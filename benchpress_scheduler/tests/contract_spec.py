"""The API as data, with no Frappe import. One source for test_api_contract.py, test_api_doc.py and the generated
docs/API.md and docs/openapi.json (gen_api_doc.py).

SPEC: one row per method: (module, method, verbs, who, signature, sample_args)
  module: the file in benchpress_scheduler/api.
  who: "guest" (no sign-in, rate limited), "HA" (Scheduler Host or Admin), "A" (Scheduler Admin), "SM" (System Manager
  only: Benchpress staff, SEC-01).
  signature: the argument list exactly as it must read in `inspect.signature`, without parentheses.
Sample values are invented and obviously fake.

PUBLISHED: {(module, method): entry}, the methods promised as stable (docs/STABILITY.md). A SPEC row with no entry is
internal. Every entry has every key:
  summary: one line.
  returns: a tuple of answers, one per variant of what the method puts in `message`. Each is
    {"when": str, "shape": "object" | "list", "keys": tuple}. "keys" are in every answer of that variant; for a "list"
    they are the keys of each item. "when" is "" when there is only one variant. Nested keys appear only in "note".
  hidden_params: parameters in the signature that are left out of the reference.
  get_omits: parameters a GET must not send (POST only).
  note: what a caller needs to know, "" for nothing.

REST: {doctype: (access, rule)} for every doctype that is not a child table.
ERRORS: {sched_error code: HTTP status}."""

TOKEN = ("FAKE-TOKEN_0123456789abcdefghijklmnopqrstuvwxyz")[:43]  # 43 URL-safe characters, fake
assert len(TOKEN) == 43
IDEM = "idem-0123456789abcdef"
START = "2026-12-08T05:30:00Z"
REF = "h/demo-host-one/intro-call"
UID = "bk_DEMO0001"

SPEC = [
	# --- api/public.py (plan §3.2)
	("public", "get_public_page", ("GET",), "guest", "event_ref: str, preview: int = 0", {"event_ref": REF}),
	("public", "get_slots", ("GET", "POST"), "guest", "event_ref: str, month: str, reschedule_token: str = '', preview: int = 0", {"event_ref": REF, "month": "2026-12"}),
	(
		"public", "create_booking", ("POST",), "guest",
		"event_ref: str, start: str, name: str, email: str, tz: str, answers: dict, consent: bool, idempotency_key: str, website: str = '', form_stamp: str = '', captcha: str = ''",
		{"event_ref": REF, "start": START, "name": "Asha Demo", "email": "asha.demo@example.com", "tz": "Asia/Kolkata", "answers": {"company_name": "Demo Co"}, "consent": True, "idempotency_key": IDEM},
	),
	("public", "get_booking", ("POST",), "guest", "token: str", {"token": TOKEN}),
	("public", "reschedule_booking", ("POST",), "guest", "token: str, start: str, idempotency_key: str", {"token": TOKEN, "start": START, "idempotency_key": IDEM}),
	("public", "cancel_booking", ("POST",), "guest", "token: str, reason: str = ''", {"token": TOKEN, "reason": "Demo: plans changed"}),
	# --- api/host.py (plan §3.3)
	("host", "get_dashboard", ("GET",), "HA", "", {}),
	("host", "list_event_types", ("GET",), "HA", "scope: str = 'mine'", {}),
	("host", "get_event_type", ("GET",), "HA", "name: str", {"name": "ET-DEMO-0001"}),
	("host", "get_event_defaults", ("GET",), "HA", "", {}),
	(
		"host", "list_bookings", ("GET",), "HA",
		"tab: str, event_type: str = '', host: str = '', date_from: str = '', date_to: str = '', search: str = '', page: int = 1, page_size: int = 20",
		{"tab": "upcoming"},
	),
	("host", "get_booking", ("GET",), "HA", "uid: str", {"uid": UID}),
	("host", "cancel_booking", ("POST",), "HA", "uid: str, reason: str = ''", {"uid": UID, "reason": "Demo: host unavailable"}),
	("host", "reschedule_booking", ("POST",), "HA", "uid: str, start: str", {"uid": UID, "start": START}),
	("host", "accept_booking", ("POST",), "HA", "uid: str", {"uid": UID}),
	("host", "decline_booking", ("POST",), "HA", "uid: str, reason: str = ''", {"uid": UID, "reason": "Demo: not a fit"}),
	("host", "get_reschedule_slots", ("GET",), "HA", "uid: str, month: str", {"uid": UID, "month": "2026-12"}),
	("host", "list_teams", ("GET",), "HA", "", {}),
	("host", "get_team_counts", ("GET",), "HA", "name: str, days: int = 30", {"name": "TEAM-DEMO-0001"}),
	# T-06 (UI redesign, plan 40 §3.1): admin-first setup state
	("host", "get_setup_state", ("GET",), "HA", "", {}),
	# --- api/admin.py (plan §3.4)
	("admin", "list_hosts", ("GET",), "A", "", {}),
	("admin", "make_me_host", ("POST",), "A", "", {}),
	("admin", "get_health", ("GET",), "A", "", {}),
	("admin", "get_landing_link_status", ("GET",), "A", "", {}),
	# T-06 (UI redesign, plan 40 §3.2): invite states, computed for real from T-19 (tests/test_invite_states.py); a resend
	# is Frappe's resend_invitation, limited by invites.resend_invitation
	("admin", "list_invite_states", ("GET",), "A", "", {}),
	# A-03 (assignment rules plan §5, docs/assignment-rules/41-api.md): admin only
	("admin", "list_assignment_rules", ("GET",), "A", "", {}),
	("admin", "get_assignment_rule_options", ("GET",), "A", "", {}),
	# --- api/integrations.py (plan §3.5)
	("integrations", "get_cards", ("GET",), "HA", "", {}),
	("integrations", "get_location_options", ("GET",), "HA", "", {}),
	("integrations", "save_google_client", ("POST",), "SM", "client_id: str, client_secret: str", {"client_id": "FAKE-CLIENT-ID", "client_secret": "FAKE-CLIENT-SECRET"}),
	("integrations", "use_sign_in_google_client", ("POST",), "SM", "", {}),
	("integrations", "begin_oauth", ("POST",), "HA", "provider: str, scope: str", {"provider": "google", "scope": "host"}),
	("integrations", "test_connection", ("POST",), "HA", "provider: str, scope: str", {"provider": "google", "scope": "host"}),
	("integrations", "disconnect", ("POST",), "HA", "provider: str, scope: str", {"provider": "google", "scope": "host"}),
	("integrations", "set_calendar_selection", ("POST",), "HA", "provider: str, calendars: list", {"provider": "google", "calendars": ["primary"]}),
	("integrations", "get_mail_state", ("GET",), "HA", "", {}),
	("integrations", "begin_gmail_connect", ("POST",), "HA", "", {}),
	("integrations", "finish_gmail_connect", ("POST",), "HA", "", {}),
	("integrations", "disconnect_mail", ("POST",), "HA", "", {}),
	("integrations", "list_jobs", ("GET",), "A", "booking_uid: str = '', provider: str = '', status: str = '', page: int = 1", {}),
	("integrations", "retry_job", ("POST",), "A", "name: str", {"name": "JOB-DEMO-0001"}),
	("integrations", "list_webhooks", ("GET",), "A", "", {}),
	("integrations", "save_webhook", ("POST",), "A", "webhook: dict", {"webhook": {"url": "http://127.0.0.1:9099/hook", "events": ["booking.created"]}}),
	("integrations", "rotate_webhook_secret", ("POST",), "A", "name: str", {"name": "WH-DEMO-0001"}),
	("integrations", "delete_webhook", ("POST",), "A", "name: str", {"name": "WH-DEMO-0001"}),
	("integrations", "send_test_webhook", ("POST",), "A", "name: str", {"name": "WH-DEMO-0001"}),
	# --- api/reports.py (R-APP-10)
	("reports", "get_report_filters", ("GET",), "HA", "", {}),
	(
		"reports", "get_report", ("GET",), "HA",
		"period: str = 'this_month', date_from: str = '', date_to: str = '', event_type: str = '', team: str = '', host: str = ''",
		{},
	),
	(
		"reports", "export_csv", ("GET",), "HA",
		"period: str = 'this_month', date_from: str = '', date_to: str = '', event_type: str = '', team: str = '', host: str = ''",
		{},
	),
	("reports", "set_no_show", ("POST",), "HA", "uid: str, no_show: bool = True", {"uid": UID}),
]

# Plan §3.2: per-method limits (ip_limit, event_ref_limit or None for the token methods).
GUEST_LIMITS = {
	"get_public_page": (300, 12000),
	"get_slots": (100, 6000),
	"create_booking": (20, 100),
	"get_booking": (60, None),
	"reschedule_booking": (20, None),
	"cancel_booking": (20, None),
}


def _object(*keys, when=""):
	return {"when": when, "shape": "object", "keys": keys}


def _list(*keys, when=""):
	return {"when": when, "shape": "list", "keys": keys}


def _published(summary, *returns, note="", hidden_params=(), get_omits=()):
	return {"summary": summary, "returns": returns, "hidden_params": hidden_params, "get_omits": get_omits, "note": note}


_BOOKING_ROW = _object(
	"uid", "status", "event_title", "color", "kind", "start", "end", "invitee_name", "invitee_email", "hosts",
	"location_type", "no_show",
)
_NEW_BOOKING = _object("booking", "manage_token", "ics", "replayed")
_SLOTS = _object("month", "duration_minutes", "slots")

PUBLISHED = {
	("public", "get_public_page"): _published(
		"What a booking page shows: a host's list of event types, or one event type.",
		_object("host", "events", when="A host page, `h/<host>`"),
		_object("host", "event", when="A host's event type, `h/<host>/<event>`"),
		_object("team", "event", when="A team's event type, `t/<team>/<event>`"),
		hidden_params=("preview",),
		note="`event.questions` lists the questions to answer in `create_booking`; `key` is the key to use in `answers`. `event.form_stamp` is the value to send back as `form_stamp`.",
	),
	("public", "get_slots"): _published(
		"The free start times of an event type in one month.",
		_SLOTS,
		hidden_params=("preview",),
		get_omits=("reschedule_token",),
		note="`month` is `YYYY-MM` and must be inside the booking window. To list times for moving a booking, send its manage token as `reschedule_token`, with POST only. Each item of `slots` has `start`, the value to book with.",
	),
	("public", "create_booking"): _published(
		"Books a time.",
		_NEW_BOOKING,
		hidden_params=("website",),
		note=(
			"`start` is UTC as `2026-12-08T05:30:00Z`, `tz` is an IANA time zone, and `answers` is an object keyed by question `key`. "
			"`consent` must be true when the workspace has a consent text. "
			"`idempotency_key` is 16 to 64 letters, digits, `-` or `_`: send the same one when you retry, and the answer has `replayed` true and an empty `manage_token`. "
			"Keep `manage_token`: the three methods for an invitee take it as `token`. "
			"A reschedule, also one by a host, replaces it, and it expires 7 days after the meeting ends. "
			"`form_stamp` comes from `get_public_page`: a booking sent less than 2 seconds after it was made is refused, and one without it gets a tighter limit. "
			"`captcha` is the Cloudflare Turnstile answer, needed when the workspace has Turnstile on."
		),
	),
	("public", "get_booking"): _published(
		"The invitee's own booking, opened by its manage token.",
		_object("booking", "invitee_email", "answers", "event_ref", "ics"),
	),
	("public", "reschedule_booking"): _published(
		"The invitee moves their booking to another time.",
		_NEW_BOOKING,
		note="The answer carries a new `manage_token` and the old one stops working. A retry with the old token and the same `idempotency_key` within 10 minutes answers `replayed` true with an empty `manage_token`.",
	),
	("public", "cancel_booking"): _published(
		"The invitee cancels their booking.",
		_object("booking"),
		note="`reason` is at most 500 characters.",
	),
	("host", "list_event_types"): _published(
		"The event types you may see.",
		_list(
			"name", "title", "slug", "route_key", "url", "kind", "duration_minutes", "color", "is_active", "owner_kind",
			"owner_label", "upcoming",
		),
		note="`scope` is `mine`, `team` or `all`.",
	),
	("host", "list_bookings"): _published(
		"One page of bookings and how many there are.",
		_object("rows", "total", "total_capped"),
		note=(
			"`tab` is `upcoming`, `pending`, `past` or `cancelled`. "
			"`event_type` takes an event type's document name (`name` in `list_event_types`) and `host` a Scheduler Host document name. "
			"`date_from` and `date_to` are `YYYY-MM-DD`, days in your host time zone (the workspace default without a host profile). "
			"`page_size` is at most 100, and paging stops at 10,000 rows: narrow the dates to see further. "
			"When `total_capped` is true there may be more bookings than `total` says. "
			"Each item of `rows` has the same keys as the answer of `cancel_booking`; its `uid` is what the other host methods take."
		),
	),
	("host", "get_booking"): _published(
		"One booking with its history and the state of its calendar, mail and webhook jobs.",
		_object("booking", "history", "integrations"),
	),
	("host", "cancel_booking"): _published("Cancels a booking.", _BOOKING_ROW),
	("host", "reschedule_booking"): _published(
		"Moves a booking to another time.",
		_BOOKING_ROW,
		note="`start` is UTC as `2026-12-08T05:30:00Z`. `get_reschedule_slots` lists the free times.",
	),
	("host", "accept_booking"): _published(
		"Accepts a booking that waits for an answer.",
		_BOOKING_ROW,
		note="A request past its deadline becomes `Expired` and is answered with `INVALID`.",
	),
	("host", "decline_booking"): _published("Declines a booking that waits for an answer.", _BOOKING_ROW),
	("host", "get_reschedule_slots"): _published(
		"The free start times in one month for moving a booking.",
		_SLOTS,
		note="`month` is `YYYY-MM`. Each item of `slots` has `start`, the value to book with.",
	),
	("reports", "set_no_show"): _published(
		"Marks a past meeting as a no-show, or takes the mark off.",
		_object("uid", "no_show", "no_show_at", "no_show_by"),
		note="Only a meeting that has ended and is `Confirmed` or `Completed` can be marked. `no_show` false takes the mark off.",
	),
}

REST = {
	"Scheduler Event Type": (
		"Read and write",
		"Host: create, edit and delete their own. Team members read the team's; team managers create, edit and delete them. A host or team manager sets the owner only when creating it. Admins: all, and they can change the owner",
	),
	"Scheduler Schedule": ("Read and write", "Host: create, edit and delete their own. Admins: all"),
	"Scheduler Team": ("Read and write", "Members read. Managers edit it, but not `members`. Only admins create, delete or change members"),
	"Scheduler Host": (
		"Read and write",
		"Every host reads active hosts, without `user` (the email address). A host edits their own, but not `user` or `is_active`. "
		"Only admins create or delete. Only a System Manager writes `user`, which a new host needs: a Scheduler Admin adds hosts by inviting them",
	),
	"Scheduler Assignment Rule": ("Read and write", "Admins only"),
	"Scheduler Settings": ("Read and write", "Admins only. A Scheduler Admin neither sees nor changes the System Manager fields"),
	"Scheduler Branding": ("Read and write", "Admins only"),
	"Scheduler Booking": (
		"Read only",
		"**Read only.** Host: bookings they are on. Team manager: also the team's. Admins: all. Never write it, even as System Manager: "
		"that skips availability and overlap checks, mail, calendar jobs and the manage link. Token, idempotency and session fields are internal",
	),
	"Scheduler Connection": ("Internal", "Internal, not for integrations"),
	"Scheduler Job": ("Internal", "Internal, not for integrations"),
	"Scheduler Webhook": ("Internal", "Internal, not for integrations"),
}

ERRORS = {
	"INVALID": 417,
	"FORBIDDEN": 403,
	"NOT_FOUND": 404,
	"SLOT_TAKEN": 409,
	"EMAIL_CAP": 409,
	"OUTSIDE_WINDOW": 417,
	"NOT_CONFIGURED": 409,
	"RATE_LIMITED": 429,
}
