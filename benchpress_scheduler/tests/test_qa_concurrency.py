"""T-39: double-booking concurrency over HTTP, and the get_slots speed run.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_qa_concurrency

The test starts its own server pinned to scheduler.localhost on 127.0.0.1:8039 (developer mode, as the bench is), because
the container's public port serves the wedding site. It stops it again. Fixtures are committed so the server sees them and
are removed in tearDownClass: users t12.t39*, slugs t12-t39*, team slugs t12-t39-team-*.

The 50-way runs raise `scheduler_rl_multiplier` in this site's site_config.json (then start the server, which caches the
config) and put it back to its old value (absent = 1) in a class cleanup. Every run clears the rate-limit counters first.

Shared helpers for test_qa_guest_surface: `QaServer`, `http_call`, `set_multiplier`, `clear_counters`, `Fx`.
"""

import json
import os
import secrets
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.engine.validation import utcnow
from benchpress_scheduler.tests import factory
from benchpress_scheduler.tests.test_eng_slots import make_event, make_host, make_schedule

PORT = int(os.environ.get("SCHED_QA_PORT", "8039"))
BASE = f"http://127.0.0.1:{PORT}"
API = "/api/method/benchpress_scheduler.api.public."
PREFIX = "t39"
RAISED = 1000


# ------------------------------------------------------------------------------------------------ server
class QaServer:
	"""A werkzeug server pinned to this site. Started if nothing answers on the port, stopped by `stop()` only if we started it."""

	proc = None
	log_path = "/tmp/qa-8039.log"

	@classmethod
	def alive(cls) -> bool:
		try:
			with urllib.request.urlopen(f"{BASE}/api/method/ping", timeout=2) as r:
				return r.status == 200
		except Exception:
			return False

	@classmethod
	def start(cls) -> None:
		"""Always a fresh process: frappe caches site_config per process, so a changed `scheduler_rl_multiplier` is only seen by a new one."""
		subprocess.run(["pkill", "-f", f"serve --port {PORT}"], check=False)
		for _ in range(20):
			if not cls.alive():
				break
			time.sleep(0.3)
		sites = os.path.join(frappe.utils.get_bench_path(), "sites")
		py = os.path.join(frappe.utils.get_bench_path(), "env", "bin", "python")
		log = open(cls.log_path, "ab")  # noqa: SIM115
		cls.proc = subprocess.Popen(
			[py, "-m", "frappe.utils.bench_helper", "frappe", "--site", frappe.local.site, "serve", "--port", str(PORT), "--noreload"],
			cwd=sites, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
		)
		for _ in range(60):
			if cls.alive():
				return
			time.sleep(0.5)
		raise RuntimeError("QA server did not start; see " + cls.log_path)

	@classmethod
	def stop(cls) -> None:
		if cls.proc:
			cls.proc.terminate()
			try:
				cls.proc.wait(10)
			except Exception:
				cls.proc.kill()
			cls.proc = None


REPORT_FILE = "/tmp/qa-t39-report.txt"  # the test runner swallows prints; qa/probes/run_probes.sh shows this file


def report(line: str) -> None:
	with open(REPORT_FILE, "a") as f:
		f.write(line + "\n")


TRANSCRIPT: list[str] = []  # every raw guest answer seen by http_call (test_qa_guest_surface greps it for host emails)


def http_call(method, body=None, headers=None, http="POST", query=""):
	"""(status, parsed json or text, response headers). Never raises on a 4xx or 5xx."""
	url = f"{BASE}{API}{method}{query}"
	data = json.dumps(body).encode() if body is not None and http == "POST" else None
	hdrs = {"Content-Type": "application/json", "Accept": "application/json", **(headers or {})}
	req = urllib.request.Request(url, data=data, headers=hdrs, method=http)
	try:
		with urllib.request.urlopen(req, timeout=60) as r:
			status, raw, rh = r.status, r.read(), r.headers
	except urllib.error.HTTPError as e:
		status, raw, rh = e.code, e.read(), e.headers
	TRANSCRIPT.append(raw.decode("utf-8", "replace"))
	try:
		return status, json.loads(raw), rh
	except ValueError:
		return status, raw.decode("utf-8", "replace"), rh


def code_of(payload):
	return (payload or {}).get("sched_error", {}).get("code") if isinstance(payload, dict) else None


def set_multiplier(value):
	"""Write `scheduler_rl_multiplier` to this site's site_config.json (None removes the key). Returns the old value.
	The pinned server re-reads the file on every request."""
	old = frappe.conf.get("scheduler_rl_multiplier")
	path = frappe.get_site_path("site_config.json")
	with open(path) as f:
		conf = json.load(f)
	if value is None:
		conf.pop("scheduler_rl_multiplier", None)
		frappe.conf.pop("scheduler_rl_multiplier", None)
	else:
		conf["scheduler_rl_multiplier"] = value
		frappe.conf["scheduler_rl_multiplier"] = value
	with open(path, "w") as f:
		json.dump(conf, f, indent=1, sort_keys=True)
	return old


def clear_counters():
	from benchpress_scheduler.demo.tools import reset_rate_limits

	return reset_rate_limits(quiet=True)


def start_in(days=3, hour=10):
	d = (utcnow() + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
	while d.weekday() >= 5:  # the fixture schedule is Monday to Friday
		d += timedelta(days=1)
	return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def body(ref, start, **kw):
	b = {"event_ref": ref, "start": start, "name": "Demo Invitee", "email": f"demo.{secrets.token_hex(5)}@example.com",
		"tz": "Europe/Berlin", "answers": {}, "consent": True, "idempotency_key": "t39-" + secrets.token_hex(12)}
	b.update(kw)
	return b


# ------------------------------------------------------------------------------------------------ fixtures
class Fx:
	"""Committed hosts, events and teams under the t39 prefix."""

	n = 0

	@classmethod
	def wipe(cls):
		factory.retry_on_deadlock(cls._wipe)

	@classmethod
	def _wipe(cls):
		frappe.db.rollback()
		hosts = frappe.get_all("Scheduler Host", filters={"slug": ("like", f"t12-{PREFIX}%")}, pluck="name")
		if hosts:
			events = set(frappe.get_all("Scheduler Event Type", filters={"host": ("in", hosts)}, pluck="name"))
			events |= set(frappe.get_all("Scheduler Event Host", filters={"host": ("in", hosts)}, pluck="parent"))
			books = set(frappe.get_all("Scheduler Booking Host", filters={"host": ("in", hosts)}, pluck="parent"))
		else:
			events, books = set(), set()
		if events:
			books |= set(frappe.get_all("Scheduler Booking", filters={"event_type": ("in", list(events))}, pluck="name"))
		for n in books:
			for j in frappe.get_all("Scheduler Job", filters={"booking": n}, pluck="name"):
				frappe.delete_doc("Scheduler Job", j, force=True, ignore_permissions=True)
			frappe.delete_doc("Scheduler Booking", n, force=True, ignore_permissions=True)
		for n in events:
			frappe.delete_doc("Scheduler Event Type", n, force=True, ignore_permissions=True)
		for n in frappe.get_all("Scheduler Team", filters={"slug": ("like", f"t12-{PREFIX}-team-%")}, pluck="name"):
			frappe.db.delete("Scheduler Team Member", {"parent": n})
			frappe.delete_doc("Scheduler Team", n, force=True, ignore_permissions=True)
		for n in hosts:
			frappe.db.set_value("Scheduler Host", n, "default_schedule", None)
		if hosts:
			for n in frappe.get_all("Scheduler Schedule", filters={"host": ("in", hosts)}, pluck="name"):
				frappe.delete_doc("Scheduler Schedule", n, force=True, ignore_permissions=True)
		for n in hosts:
			frappe.delete_doc("Scheduler Host", n, force=True, ignore_permissions=True)
		for u in frappe.get_all("User", filters={"email": ("like", f"t12.{PREFIX}%")}, pluck="name"):
			frappe.delete_doc("User", u, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep
		factory.purge_mail("t12.")

	@classmethod
	def purge_bookings(cls):
		factory.retry_on_deadlock(cls._purge_bookings)

	@classmethod
	def _purge_bookings(cls):
		frappe.db.rollback()
		hosts = frappe.get_all("Scheduler Host", filters={"slug": ("like", f"t12-{PREFIX}%")}, pluck="name")
		if hosts:
			for n in set(frappe.get_all("Scheduler Booking Host", filters={"host": ("in", hosts)}, pluck="parent")):
				for j in frappe.get_all("Scheduler Job", filters={"booking": n}, pluck="name"):
					frappe.delete_doc("Scheduler Job", j, force=True, ignore_permissions=True)
				frappe.delete_doc("Scheduler Booking", n, force=True, ignore_permissions=True)
		frappe.db.commit()  # nosemgrep

	@classmethod
	def host(cls, tag):
		cls.n += 1
		h = make_host(f"{PREFIX}{tag}{cls.n}")
		s = make_schedule(h.name)
		frappe.db.set_value("Scheduler Host", h.name, "default_schedule", s.name)
		frappe.db.commit()  # nosemgrep
		return h

	@classmethod
	def own(cls, host, **kw):
		ev = make_event(host=host.name, **kw)
		frappe.db.commit()  # nosemgrep
		return ev

	@classmethod
	def team(cls, kind, rotating=(), fixed=(), **kw):
		team = frappe.get_doc(
			{"doctype": "Scheduler Team", "title": "T39 team", "slug": f"t12-{PREFIX}-team-{frappe.generate_hash(length=6).lower()}",
			 "members": [{"host": h.name} for h in [*fixed, *rotating]]}
		).insert(ignore_permissions=True)
		rows = [{"host": h.name, "role": "Fixed"} for h in fixed] + [
			{"host": h.name, "role": "Rotating", "priority": "Medium", "weight": 100} for h in rotating
		]
		ev = make_event(team=team.name, kind=kind, hosts=rows, **kw)
		frappe.db.commit()  # nosemgrep
		return ev


# ------------------------------------------------------------------------------------------------ the tests
class TestQaConcurrency(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		Fx.wipe()
		cls._old_mult = set_multiplier(RAISED)
		QaServer.start()
		cls.addClassCleanup(cls._restore)
		cls.h1, cls.h2, cls.h3 = Fx.host("a"), Fx.host("b"), Fx.host("c")
		cls.solo = Fx.own(cls.h1)
		cls.group = Fx.own(cls.h3, kind="Group", seats=4)
		cls.coll = Fx.team("Collective", fixed=[cls.h1, cls.h2])
		cls.rr = Fx.team("Round robin", rotating=[cls.h1])
		open(REPORT_FILE, "w").close()

	@classmethod
	def _restore(cls):
		set_multiplier(cls._old_mult)
		frappe.db.rollback()
		Fx.wipe()
		QaServer.stop()
		assert float(frappe.conf.get("scheduler_rl_multiplier") or 1) == (float(cls._old_mult or 1))

	def setUp(self):
		self.addCleanup(Fx.purge_bookings)
		Fx.purge_bookings()
		clear_counters()

	def fire(self, jobs, workers=None):
		"""`jobs` = list of (event_ref, start). All requests are released at once by a barrier."""
		barrier = threading.Barrier(len(jobs))

		def one(job):
			ref, start = job
			barrier.wait(30)
			return http_call("create_booking", body(ref, start))

		with ThreadPoolExecutor(workers or len(jobs)) as pool:
			return list(pool.map(one, jobs))

	def tally(self, results):
		out = {}
		for status, payload, _ in results:
			key = (status, code_of(payload) or ("OK" if isinstance(payload, dict) and "message" in payload else "?"))
			out[key] = out.get(key, 0) + 1
		return out

	def confirmed(self, start, events=None):
		filters = {"status": ["in", ["Confirmed", "Pending"]], "start_utc": start.replace("T", " ").rstrip("Z")}
		if events:
			filters["event_type"] = ["in", events]
		return frappe.get_all("Scheduler Booking", filters=filters, pluck="name")

	def test_50_creates_for_one_one_on_one_slot(self):
		start = start_in(4)
		res = self.fire([(self.solo.route_key, start)] * 50)
		t = self.tally(res)
		report(f"[T-39 concurrency] one-on-one x50 (HTTP, 1 host, 1 slot): {t}")
		self.assertEqual(t.get((200, "OK")), 1, t)
		self.assertEqual(t.get((409, "SLOT_TAKEN")), 49, t)
		self.assertEqual(sum(t.values()), 50)
		self.assertFalse([s for s, _, _ in res if s >= 500], t)
		frappe.db.rollback()
		self.assertEqual(len(self.confirmed(start, [self.solo.name])), 1)
		ok = next(p for s, p, _ in res if s == 200)["message"]
		self.assertEqual(ok["booking"]["status"], "Confirmed")

	def test_group_slot_with_n_seats_gives_exactly_n(self):
		start = start_in(4)
		res = self.fire([(self.group.route_key, start)] * 30)
		t = self.tally(res)
		report(f"[T-39 concurrency] group seats=4 x30: {t}")
		self.assertEqual(t.get((200, "OK")), 4, t)
		self.assertFalse([s for s, _, _ in res if s >= 500], t)
		self.assertEqual(sum(v for k, v in t.items() if k != (200, "OK")), 26, t)
		self.assertTrue(all(k[1] == "SLOT_TAKEN" for k in t if k != (200, "OK")), t)
		frappe.db.rollback()
		self.assertEqual(len(self.confirmed(start, [self.group.name])), 4)

	def test_collective_round_robin_and_one_on_one_sharing_a_host_give_exactly_one(self):
		start = start_in(5)
		refs = [self.solo.route_key, self.coll.route_key, self.rr.route_key]
		res = self.fire([(refs[i % 3], start) for i in range(48)])
		t = self.tally(res)
		report(f"[T-39 concurrency] one-on-one + collective + round robin sharing a host, x48 over the three: {t}")
		self.assertEqual(t.get((200, "OK")), 1, t)
		self.assertEqual(t.get((409, "SLOT_TAKEN")), 47, t)
		self.assertFalse([s for s, _, _ in res if s >= 500], t)
		frappe.db.rollback()
		self.assertEqual(len(self.confirmed(start, [self.solo.name, self.coll.name, self.rr.name])), 1)
		# the host row carries it: h1 has exactly one active booking at that start
		rows = frappe.get_all("Scheduler Booking Host", filters={"host": self.h1.name}, pluck="parent")
		active = frappe.get_all("Scheduler Booking", filters={"name": ("in", rows or ["~none~"]), "status": "Confirmed", "start_utc": start.replace("T", " ").rstrip("Z")}, pluck="name")
		self.assertEqual(len(active), 1)

	def test_get_slots_31_days_p95_under_500ms(self):
		month = start_in(3)[:7]
		# a 31-day month: pick a month that has 31 days inside the booking window if possible
		for d in range(1, 90):
			m = (utcnow() + timedelta(days=d)).strftime("%Y-%m")
			if m[-2:] in ("01", "03", "05", "07", "08", "10", "12"):
				month = m
				break
		# some busy time so the engine has real work to do
		for i in range(12):
			http_call("create_booking", body(self.solo.route_key, start_in(10 + i, 9 + (i % 3))))
		times = []
		clear_counters()
		for _ in range(50):
			t0 = time.perf_counter()
			status, payload, _ = http_call("get_slots", http="GET", query=f"?event_ref={self.solo.route_key}&month={month}")
			times.append((time.perf_counter() - t0) * 1000)
			self.assertEqual(status, 200, payload)
		times.sort()
		p95 = times[int(len(times) * 0.95) - 1]
		line = (f"get_slots month {month}: p50 {statistics.median(times):.0f} ms, p95 {p95:.0f} ms, max {times[-1]:.0f} ms "
			f"over 50 HTTP runs (dev server, developer mode)")
		report("[T-39 speed] " + line)
		self.assertLess(p95, 500, line)

	def test_zz_multiplier_is_back_afterwards(self):
		# runs last by name; the class cleanup restores the old value, this pins what 'old' was
		self.assertIn(self._old_mult, (None, 1, 1.0))
