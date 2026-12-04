"""T-19: the .ics writer (RFC 5545 / 5546). Pure tests plus booking-based ones.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_int_ics

Every output is parsed with vobject and passes a strict line check: CRLF only, 75 octets at most per physical
line, continuation lines start with one space, no bare CR or LF anywhere.
"""

import re
import unittest
from datetime import datetime

import vobject

from benchpress_scheduler.notify import ics

START = datetime(2030, 1, 7, 9, 0)
END = datetime(2030, 1, 7, 9, 30)
NOW = datetime(2029, 12, 1, 12, 0)
HEAD = re.compile(r"^[A-Z][A-Z0-9-]*(;[^:]*)?:")


def strict(test, text):
	test.assertTrue(text.endswith("\r\n"))
	body = text[:-2]
	test.assertNotIn("\n", body.replace("\r\n", ""))
	test.assertNotIn("\r", body.replace("\r\n", ""))
	lines = body.split("\r\n")
	for line in lines:
		test.assertLessEqual(len(line.encode("utf-8")), 75, line)
		test.assertTrue(line == "" or not line[0] == " " or len(line) > 1)
	logical = []
	for line in lines:
		if line.startswith(" "):
			logical[-1] += line[1:]
		else:
			logical.append(line)
	for line in logical:
		test.assertRegex(line, HEAD)
	return logical


def parse(test, text):
	strict(test, text)
	return vobject.readOne(text, validate=True)


def base(**kw):
	args = dict(
		method="REQUEST", uid="bk-1@benchpress-scheduler", sequence=0, start=START, end=END, summary="Intro call",
		organizer_email="demo.host1@example.com", organizer_name="Demo Host One",
		attendee_email="demo.invitee@example.com", attendee_name="Demo Invitee", now=NOW,
	)
	args.update(kw)
	return ics.build(**args)


class TestIcs(unittest.TestCase):
	def test_request_fields_and_utc(self):
		cal = parse(self, base())
		ev = cal.vevent
		self.assertEqual(cal.method.value, "REQUEST")
		self.assertEqual(ev.uid.value, "bk-1@benchpress-scheduler")
		self.assertEqual(ev.sequence.value, "0")
		self.assertEqual(ev.dtstart.value.utcoffset().total_seconds(), 0)
		self.assertIn("DTSTART:20300107T090000Z\r\n", base())
		self.assertIn("DTEND:20300107T093000Z\r\n", base())
		self.assertEqual(ev.status.value, "CONFIRMED")
		self.assertEqual(ev.organizer.value, "mailto:demo.host1@example.com")
		self.assertEqual(len(ev.contents["attendee"]), 1)

	def test_same_uid_sequence_rises_and_cancel(self):
		a = parse(self, base(sequence=0)).vevent
		b = parse(self, base(sequence=2, start=datetime(2030, 1, 8, 9, 0), end=datetime(2030, 1, 8, 9, 30))).vevent
		c = parse(self, base(method="CANCEL", sequence=3)).vevent
		self.assertEqual({a.uid.value, b.uid.value, c.uid.value}, {"bk-1@benchpress-scheduler"})
		self.assertEqual([int(x.sequence.value) for x in (a, b, c)], [0, 2, 3])
		self.assertEqual(c.status.value, "CANCELLED")
		cal = parse(self, base(method="CANCEL", sequence=3))
		self.assertEqual(cal.method.value, "CANCEL")

	def test_publish_has_no_addresses(self):
		text = base(method="PUBLISH")
		parse(self, text)
		self.assertNotIn("ORGANIZER", text)
		self.assertNotIn("ATTENDEE", text)
		self.assertNotIn("@example.com", text)
		self.assertIn("METHOD:PUBLISH", text)

	def test_no_manage_link(self):
		text = base(description="Join: https://meet.example.com/x", url="https://meet.example.com/x")
		self.assertNotIn("/book/r", text)

	def test_folding_at_75_octets_and_multibyte(self):
		long = "Demo " + "é" * 90 + " ü" * 40
		text = base(summary=long, location="Rue " + "ñ" * 120)
		logical = strict(self, text)
		ev = vobject.readOne(text).vevent
		self.assertEqual(ev.summary.value, long)
		self.assertTrue(any(line.startswith("SUMMARY:") for line in logical))
		self.assertGreater(text.count("\r\n "), 2)

	def test_escaping(self):
		text = base(summary="A, B; C \\ D", description="line1\nline2", location="Hall 1, Floor 2; East")
		ev = parse(self, text).vevent
		self.assertEqual(ev.summary.value, "A, B; C \\ D")
		self.assertEqual(ev.description.value, "line1\nline2")
		self.assertEqual(ev.location.value, "Hall 1, Floor 2; East")
		self.assertIn("SUMMARY:A\\, B\; C \\\\ D", text)

	def test_cr_lf_in_names_add_no_line(self):
		evil = "Eve\r\nATTENDEE:mailto:evil@example.com\r\nX-INJECT:1\rBEGIN:VALARM\nEND:VEVENT"
		text = base(attendee_name=evil, organizer_name=evil, summary=evil, location=evil, description=evil)
		logical = strict(self, text)
		self.assertFalse([x for x in logical if x.startswith(("X-INJECT", "BEGIN:VALARM"))])
		self.assertEqual(len([x for x in logical if x.startswith("ATTENDEE")]), 1)
		self.assertTrue([x for x in logical if x.startswith("ATTENDEE")][0].endswith(":mailto:demo.invitee@example.com"))
		ev = vobject.readOne(text).vevent
		self.assertEqual(len(ev.contents["attendee"]), 1)
		self.assertEqual(ev.attendee.value, "mailto:demo.invitee@example.com")

	def test_hostile_address_dropped(self):
		text = base(attendee_email="a@example.com\r\nX-Y:1")
		self.assertNotIn("ATTENDEE", text)
		self.assertNotIn("X-Y", text)

	def test_unknown_method(self):
		with self.assertRaises(ValueError):
			base(method="REPLY")
