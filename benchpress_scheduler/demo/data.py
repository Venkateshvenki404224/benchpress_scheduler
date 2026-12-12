"""T-38: the demo data, as plain Python. The people and bookings are invented (demo.*@example.com); the workspace is
branded Benchpress (owner, 12 Dec 2026; it was the invented "Demo Co").

Nothing here touches the database. `load.py` reads these tables and builds the rows.
Passwords are never part of this file: the loader reads SCHED_DEMO_PASSWORD from the environment.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

DOMAIN = "example.com"
WORKSPACE_NAME = "Benchpress"
# The demo's earlier name ("Demo Co", "Demo Co Consulting"): a site that still has it is demo data, so a reset may
# replace it.
LEGACY_DEMO_NAME_PREFIX = "Demo Co"
BRAND_COLOR = "#104CF8"  # the blue of the Benchpress logo
BRAND_ACCENT = "#348CFC"  # its lighter blue
LOGO = "/assets/benchpress_scheduler/demo/demo-logo.png"
LOGO_DARK = "/assets/benchpress_scheduler/demo/demo-logo-dark.png"
FAVICON = "/assets/benchpress_scheduler/demo/demo-mark.png"  # the square Benchpress "B": sidebar, tab icon
# Invented illustrated avatars (not photos), one per demo user key. Applied to User.user_image and Scheduler Host.photo.
AVATARS = {
	"admin": "/assets/benchpress_scheduler/demo/demo-avatar-1.png",
	"host1": "/assets/benchpress_scheduler/demo/demo-avatar-2.png",
	"host2": "/assets/benchpress_scheduler/demo/demo-avatar-3.png",
	"host3": "/assets/benchpress_scheduler/demo/demo-avatar-4.png",
}
FOOTER = "Demo data. Invented people and companies."
OUTBOX_ACCOUNT = "Demo outbox"
OUTBOX_EMAIL = f"demo.outbox@{DOMAIN}"
WEBHOOK_URL = "http://127.0.0.1:8099/hook"  # examples/webhook_receiver.py; http is only accepted in developer mode
# Without developer mode: a placeholder that never resolves (RFC 2606), loaded switched off.
WEBHOOK_PLACEHOLDER_URL = "https://hooks.example.invalid/benchpress"
WEBHOOK_URLS = (WEBHOOK_URL, WEBHOOK_PLACEHOLDER_URL)
WEBHOOK_SECRET_FILE = "/tmp/sched-demo-webhook.secret"
# ZONE_BEFORE_KEY holds the workspace zone the demo replaced (DR2-01), so `remove` and a failed load put it back
ZONE_BEFORE_KEY = "scheduler_demo_zone_before"
SITE_CONFIG_KEYS = ("mute_emails", "scheduler_demo_mode", ZONE_BEFORE_KEY)
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")

# key -> (email, full name, slug, zone, roles)
USERS = {
	"admin": ("demo.admin@" + DOMAIN, "Arjun Rao", "demo-admin", "Asia/Kolkata", ("Scheduler Admin", "Scheduler Host")),
	"host1": ("demo.host1@" + DOMAIN, "Tom Becker", "demo-host1", "Asia/Kolkata", ("Scheduler Host",)),
	"host2": ("demo.host2@" + DOMAIN, "Priya Nair", "demo-host2", "Europe/London", ("Scheduler Host",)),
	"host3": ("demo.host3@" + DOMAIN, "Lena Hoffmann", "demo-host3", "America/New_York", ("Scheduler Host",)),
}
USER_EMAILS = tuple(v[0] for v in USERS.values())
# The workspace zone (Scheduler Settings.default_timezone) of the demo: the admin's zone, the one every screen of the
# demo admin speaks in. Assignment rules judge their days in it (engine/assign.workspace_zone, DR2-01).
DEMO_ZONE = USERS["admin"][3]

# T-20 (plan §6.2): the people the demo story (step 5) and the timing run T7 invite through People. They are not
# demo rows (the admin's invite makes them), so `reset` deletes these users and their host rows by address and
# every rehearsal starts clean. None of them is ever one of the four core users above.
STORY_INVITES = (
	"demo.host4@" + DOMAIN,
	"demo.invite1@" + DOMAIN,
	"demo.invite2@" + DOMAIN,
	"demo.invite3@" + DOMAIN,
)
STORY_HOST_NAME = "Sam Okafor"
# Where the demo logos live: the shipped assets, and uploads of a demo logo file (story step 3 uploads
# demo-logo-story.png, which Frappe stores as /files/demo-logo-story*.png). `default_branding` reads these.
DEMO_LOGO_FILE_PREFIX = "demo-logo"
DEMO_LOGO_URL_PREFIXES = (
	"/assets/benchpress_scheduler/demo/",
	"/files/" + DEMO_LOGO_FILE_PREFIX,
	"/private/files/" + DEMO_LOGO_FILE_PREFIX,
)
# `reset` stamps User.last_login of the four core users at this invented time, so People shows them as signed in
# and only a new invite reads "Invited, not signed in yet".
LAST_LOGIN_DAYS_BEFORE = 7
LAST_LOGIN_UTC_TIME = "09:00"

# Weekly hours in the host's own zone. Host 2 has a 13:00 to 14:00 gap.
HOURS = {
	"default": (("09:00:00", "17:00:00"),),
	"host2": (("09:00:00", "13:00:00"), ("14:00:00", "17:00:00")),
}

TEAM = {"title": "Sales", "slug": "demo-sales", "manager": "host1", "members": ("host1", "host2", "host3")}

# key -> event type definition. `owner` is a host key or "team".
EVENT_TYPES = {
	"intro": {"owner": "host1", "title": "Intro call (30 min)", "slug": "intro-call", "kind": "One-on-one", "duration_minutes": 30,
		"location_type": "Jitsi", "description": "A short call to get to know each other.", "color": "#0F766E"},
	"support": {"owner": "team", "title": "Support call", "slug": "support-call", "kind": "Round robin", "duration_minutes": 30,
		"location_type": "Jitsi", "hosts": (("host1", "Rotating"), ("host2", "Rotating"), ("host3", "Rotating")),
		"description": "One of our support team answers. Tell us which product it is about and we send you to the right person.", "color": "#00AB55", "assignment_method": "Round Robin",
		# assignment rules plan §7 (A-07): optional, so a booking without it still goes to the next host in turn
		"questions": ({"key": "product", "label": "Which product is this about?", "type": "dropdown", "required": 0,
			"options": ("Hardware", "Software", "Billing")},)},
	"interview": {"owner": "team", "title": "Team interview", "slug": "team-interview", "kind": "Collective", "duration_minutes": 30,
		"location_type": "Jitsi", "hosts": (("host1", "Fixed"), ("host2", "Fixed")),
		"description": "Two hosts join the same call.", "color": "#805DCA"},
	"webinar": {"owner": "host1", "title": "Product webinar", "slug": "product-webinar", "kind": "Group", "duration_minutes": 60,
		"seats": 10, "show_seats_left": 1, "location_type": "Jitsi", "description": "A group session with 10 seats.", "color": "#E2A03F"},
	"consult": {"owner": "host2", "title": "Strategy consult (45 min)", "slug": "strategy-consult", "kind": "One-on-one",
		"duration_minutes": 45, "requires_confirmation": 1, "location_type": "Jitsi",
		"description": "The host confirms each request.", "color": "#E7515A"},
}

# Assignment rules plan §7 (A-07): one rule on the round robin "Support call". Bookings that answer Hardware take
# turns between Priya Nair and Lena Hoffmann; any other answer (or none) falls back to the event type's own
# Round Robin over its three rotating hosts. `days` empty = every day. `reset` deletes and makes it again, so its
# pointer (`last_host`) and the event type's (`rr_last_host`) start empty after every reset.
ASSIGNMENT_RULES = (
	{"title": "Hardware questions", "rule": "Round Robin", "priority": 10, "event_types": ("support",),
	 "question_key": "product", "answer_values": ("Hardware",), "days": (), "hosts": ("host2", "host3")},
)

# Invitees. Order matters: invitee1 .. invitee9. Invented names (owner, 12 Dec 2026: no "Demo ..." names on screen);
# the addresses stay demo.inviteeN@example.com.
INVITEE_NAMES = ("Maya Lopez", "Daniel Kim", "Aisha Khan", "Lucas Martin", "Sofia Rossi", "Kenji Sato", "Emma Clarke",
	"Omar Haddad", "Nora Lindqvist", "Ravi Shankar", "Chloe Dubois", "Mateo Silva")


def invitee(n: int) -> tuple[str, str]:
	name = INVITEE_NAMES[n - 1] if 1 <= n <= len(INVITEE_NAMES) else f"Guest {n}"
	return name, f"demo.invitee{n}@{DOMAIN}"


def next_working_day(today: date) -> date:
	"""The next Monday-to-Friday date strictly after `today` (at least one day ahead)."""
	d = today + timedelta(days=1)
	while d.weekday() >= 5:
		d += timedelta(days=1)
	return d


def previous_working_day(today: date, back: int) -> date:
	"""The `back`-th Monday-to-Friday date before `today`."""
	d = today
	while back > 0:
		d -= timedelta(days=1)
		if d.weekday() < 5:
			back -= 1
	return d


def last_login_utc(today: date) -> datetime:
	"""The invented last sign-in of the core users: the demo day minus 7 days, 09:00 UTC, as naive UTC."""
	h, m = (int(x) for x in LAST_LOGIN_UTC_TIME.split(":"))
	return datetime.combine(next_working_day(today) - timedelta(days=LAST_LOGIN_DAYS_BEFORE), time(h, m))


def local_to_utc(day: date, hhmm: str, zone: str) -> datetime:
	"""A wall-clock time in `zone` as naive UTC (zoneinfo, so DST is right)."""
	h, m = (int(x) for x in hhmm.split(":"))
	local = datetime.combine(day, time(h, m), tzinfo=ZoneInfo(zone))
	return local.astimezone(ZoneInfo("UTC")).replace(tzinfo=None)


# ------------------------------------------------------------------------------------ past history
# An invented history for the Reports page: about 70 bookings over the last 90 days. Deterministic: the same
# seed and the same day give the same rows, and the load is idempotent (the wipe removes every is_demo row).
HISTORY_SEED = 20261204
HISTORY_DAYS = 90
WEBINAR_SEATS = (5, 6, 5, 7)  # four sessions, oldest first, a few more seats each time
WEBINAR_BACK = (75, 54, 33, 12)  # about this many days back (moved to the previous Tuesday or Thursday)
HISTORY_PER_EVENT = {"intro": 17, "support": 14, "consult": 10, "interview": 6}
HISTORY_TOTAL = sum(HISTORY_PER_EVENT.values()) + sum(WEBINAR_SEATS)  # 70
HISTORY_CANCELLED = 7  # 10 percent
HISTORY_NO_SHOW = 4  # about 6 percent, among the held ones
# local start times per event, as seen in the zone of the host who runs it (every one fits that host's working hours)
HISTORY_TIMES = {
	"intro": ("09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "14:00", "14:30", "15:00", "15:30", "16:00"),
	"support": ("09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "14:00", "14:30", "15:00", "15:30", "16:00"),
	"consult": ("09:00", "09:45", "10:30", "11:15", "14:00", "14:45", "15:30", "16:15"),
	"interview": ("14:30", "15:00", "15:30", "16:00"),  # in host 1's zone; host 2 (London) is then inside 09:00 to 13:00
	"webinar": ("11:00", "15:00"),
}
HISTORY_TIMES_WEIGHT = (1, 3, 4, 4, 3, 2, 3, 4, 4, 3, 2, 1)  # peaks in late morning and early afternoon
HISTORY_ZONES = (
	"Asia/Kolkata", "Europe/London", "America/New_York", "Europe/Berlin", "Asia/Singapore", "Australia/Sydney",
	"America/Los_Angeles", "Asia/Dubai", "Africa/Johannesburg",
)
CANCEL_REASONS = (
	"Something came up, sorry.", "Clash with another meeting.", "We found the answer already.",
	"Need to move this to next quarter.", "Booked the wrong time.", "Travelling that day.", "Host is out sick.",
)
FIRST_NAMES = (
	"Asha", "Marco", "Priya", "Lena", "Tomas", "Nadia", "Kofi", "Ines", "Ravi", "Maya", "Jonas", "Amara", "Dev", "Sofia",
	"Omar", "Hana", "Luca", "Zara", "Ethan", "Mei", "Arjun", "Clara", "Yusuf", "Nora", "Kabir", "Elif", "Diego", "Tara",
)
# Ordinary invented surnames (owner, 12 Dec 2026: no "Demo"/"Sample"/"Test" puns on screen); the people stay invented.
LAST_NAMES = (
	"Alvarez", "Brennan", "Castillo", "Dalton", "Eriksen", "Fischer", "Gallo", "Hartley", "Ibarra", "Jansen",
	"Kowalski", "Lindgren", "Moreau", "Novak", "Okafor", "Pereira",
)


def _history_day(rng, today: date) -> date:
	"""A weekday in the last 90 days, denser towards today (a gentle upward trend)."""
	back = HISTORY_DAYS - int((rng.random() ** 0.7) * HISTORY_DAYS)  # 1 .. 90
	d = today - timedelta(days=back)
	while d.weekday() >= 5:
		d -= timedelta(days=1)
	return d


def history_plan(today: date) -> list[dict]:
	"""The rows of the past history, as plain dicts (no database). `hosts` is a list of (host key, role)."""
	import random

	rng = random.Random(HISTORY_SEED)
	zone_of = {k: v[3] for k, v in USERS.items()}
	people = [(f, l) for f in FIRST_NAMES for l in LAST_NAMES]
	rng.shuffle(people)
	rows: list[dict] = []
	taken: set = set()

	def add(event, hosts, local_zone, day, hhmm, **kw):
		start = local_to_utc(day, hhmm, local_zone)
		rows.append({"event": event, "hosts": hosts, "start": start, "zone": local_zone, **kw})

	def free(key, start) -> bool:
		return (key, start) not in taken

	for event, count in HISTORY_PER_EVENT.items():
		times = HISTORY_TIMES[event]
		weights = HISTORY_TIMES_WEIGHT[: len(times)] if event in ("intro", "support") else None
		for _ in range(count):
			for _try in range(50):
				day = _history_day(rng, today)
				hhmm = rng.choices(times, weights=weights)[0]
				if event == "intro":
					hosts, zone = [("host1", "Organizer")], zone_of["host1"]
				elif event == "consult":
					hosts, zone = [("host2", "Organizer")], zone_of["host2"]
				elif event == "interview":
					hosts, zone = [("host1", "Fixed"), ("host2", "Fixed")], zone_of["host1"]
				else:  # round robin: one of the three hosts, turn by turn with a little noise
					who = rng.choice(("host1", "host2", "host3"))
					hosts, zone = [(who, "Assigned")], zone_of[who]
				start = local_to_utc(day, hhmm, zone)
				keys = [(h, start) for h, _r in hosts]
				if all(free(*k) for k in keys):
					taken.update(keys)
					break
			add(event, hosts, zone, day, hhmm)
	for n_seats, back in zip(WEBINAR_SEATS, WEBINAR_BACK, strict=True):
		d = today - timedelta(days=back)
		while d.weekday() not in (1, 3):  # Tuesday or Thursday
			d -= timedelta(days=1)
		hhmm = HISTORY_TIMES["webinar"][WEBINAR_BACK.index(back) % 2]
		for _ in range(n_seats):
			add("webinar", [("host1", "Organizer")], zone_of["host1"], d, hhmm)
	rows.sort(key=lambda r: (r["start"], r["event"]))
	for i, r in enumerate(rows):
		first, last = people[i]
		r["name"] = f"{first} {last}"
		r["email"] = f"{first}.{last}@{DOMAIN}".lower()
		r["invitee_zone"] = rng.choice(HISTORY_ZONES)
		r["status"] = "Completed"
		r["no_show"] = False
		r["reason"] = ""
		r["lead_days"] = rng.randint(1, 6)
	order = list(range(len(rows)))
	rng.shuffle(order)
	for i in order[:HISTORY_CANCELLED]:
		rows[i]["status"] = "Cancelled"
		rows[i]["reason"] = rng.choice(CANCEL_REASONS)
		rows[i]["cancelled_by"] = rng.choice(("invitee", "invitee", "host"))
	for i in order[HISTORY_CANCELLED : HISTORY_CANCELLED + HISTORY_NO_SHOW]:
		rows[i]["no_show"] = True
	return rows
