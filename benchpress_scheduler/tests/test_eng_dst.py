"""T-12: DST and time-zone correctness of the availability expansion (pure, no database).

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_eng_dst
"""

import unittest
from datetime import date, datetime, time, timedelta

from benchpress_scheduler.engine import availability as av
from benchpress_scheduler.engine import tz as _tz

MIN30 = timedelta(minutes=30)


def sched(zone, *rows, overrides=()):
	return {"timezone": zone, "hours": [(d, time(*a), time(*b)) for d, a, b in rows], "overrides": list(overrides)}


def local_times(zone, pairs):
	z = _tz.zone(zone)
	return [_tz.utc_to_local(s, z).strftime("%H:%M") for s, _e in pairs]


def utc_strings(pairs):
	return [s.strftime("%Y-%m-%d %H:%M") for s, _e in pairs]


class TestDst(unittest.TestCase):
	def test_lunch_gap_has_no_13_00_slot(self):
		s = sched("UTC", ("Monday", (9, 0), (12, 0)), ("Monday", (14, 0), (17, 0)))
		got = local_times("UTC", av.day_starts(s, date(2027, 1, 11), MIN30, MIN30))
		self.assertNotIn("13:00", got)
		self.assertEqual(got[:6], ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"])
		self.assertEqual(got[6], "14:00")
		self.assertEqual(got[-1], "16:30")
		self.assertEqual(len(got), 6 + 6)

	def test_berlin_spring_forward_2027_03_28_skips_non_existent_times(self):
		z = "Europe/Berlin"
		s = sched(z, ("Sunday", (1, 0), (5, 0)))
		pairs = av.day_starts(s, date(2027, 3, 28), MIN30, MIN30)
		self.assertEqual(local_times(z, pairs), ["01:00", "01:30", "03:00", "03:30", "04:00", "04:30"])
		# 01:00 CET is 00:00Z, 03:00 CEST is 01:00Z: no hour is lost or doubled
		self.assertEqual(utc_strings(pairs)[:3], ["2027-03-28 00:00", "2027-03-28 00:30", "2027-03-28 01:00"])

	def test_berlin_spring_forward_morning_is_not_an_hour_off(self):
		z = "Europe/Berlin"
		s = sched(z, ("Saturday", (9, 0), (10, 0)), ("Sunday", (9, 0), (10, 0)))
		sat = av.day_starts(s, date(2027, 3, 27), MIN30, MIN30)
		sun = av.day_starts(s, date(2027, 3, 28), MIN30, MIN30)
		self.assertEqual(utc_strings(sat)[0], "2027-03-27 08:00")  # CET, UTC+1
		self.assertEqual(utc_strings(sun)[0], "2027-03-28 07:00")  # CEST, UTC+2
		self.assertEqual(local_times(z, sun), ["09:00", "09:30"])

	def test_berlin_fall_back_2027_10_31_ambiguous_uses_first_occurrence(self):
		z = "Europe/Berlin"
		s = sched(z, ("Sunday", (1, 0), (4, 0)))
		pairs = av.day_starts(s, date(2027, 10, 31), MIN30, MIN30)
		self.assertEqual(local_times(z, pairs), ["01:00", "01:30", "02:00", "02:30", "03:00", "03:30"])
		# 02:00 and 02:30 happen twice; the first (CEST, UTC+2) is used: 00:00Z and 00:30Z
		self.assertEqual(
			utc_strings(pairs),
			["2027-10-30 23:00", "2027-10-30 23:30", "2027-10-31 00:00", "2027-10-31 00:30", "2027-10-31 02:00", "2027-10-31 02:30"],
		)
		starts = [p[0] for p in pairs]
		self.assertEqual(len(starts), len(set(starts)))

	def test_berlin_fall_back_morning_is_not_an_hour_off(self):
		z = "Europe/Berlin"
		s = sched(z, ("Sunday", (9, 0), (10, 0)))
		self.assertEqual(utc_strings(av.day_starts(s, date(2027, 10, 31), MIN30, MIN30))[0], "2027-10-31 08:00")  # CET
		self.assertEqual(utc_strings(av.day_starts(s, date(2027, 10, 24), MIN30, MIN30))[0], "2027-10-24 07:00")  # CEST

	def test_new_york_spring_forward_2027_03_14(self):
		z = "America/New_York"
		s = sched(z, ("Sunday", (1, 0), (5, 0)))
		pairs = av.day_starts(s, date(2027, 3, 14), MIN30, MIN30)
		self.assertEqual(local_times(z, pairs), ["01:00", "01:30", "03:00", "03:30", "04:00", "04:30"])
		self.assertEqual(utc_strings(pairs)[0], "2027-03-14 06:00")  # EST, UTC-5
		self.assertEqual(utc_strings(pairs)[2], "2027-03-14 07:00")  # 03:00 EDT, UTC-4

	def test_new_york_fall_back_2027_11_07(self):
		z = "America/New_York"
		s = sched(z, ("Sunday", (0, 30), (3, 0)))
		pairs = av.day_starts(s, date(2027, 11, 7), MIN30, MIN30)
		self.assertEqual(local_times(z, pairs), ["00:30", "01:00", "01:30", "02:00", "02:30"])
		# 01:00 and 01:30 happen twice: the first occurrence is EDT (UTC-4)
		self.assertEqual(
			utc_strings(pairs),
			["2027-11-07 04:30", "2027-11-07 05:00", "2027-11-07 05:30", "2027-11-07 07:00", "2027-11-07 07:30"],
		)

	def test_new_york_working_day_offsets_on_change_days(self):
		z = "America/New_York"
		s = sched(z, ("Sunday", (9, 0), (10, 0)))
		self.assertEqual(utc_strings(av.day_starts(s, date(2027, 3, 14), MIN30, MIN30))[0], "2027-03-14 13:00")
		self.assertEqual(utc_strings(av.day_starts(s, date(2027, 3, 7), MIN30, MIN30))[0], "2027-03-07 14:00")
		self.assertEqual(utc_strings(av.day_starts(s, date(2027, 11, 7), MIN30, MIN30))[0], "2027-11-07 14:00")
		self.assertEqual(utc_strings(av.day_starts(s, date(2027, 10, 31), MIN30, MIN30))[0], "2027-10-31 13:00")

	def test_meeting_spanning_the_gap_has_its_real_length(self):
		z = "Europe/Berlin"
		s = sched(z, ("Sunday", (1, 0), (4, 0)))
		pairs = av.day_starts(s, date(2027, 3, 28), timedelta(minutes=60), MIN30)
		first = pairs[0]  # 01:00 CET to 03:00 CEST is 60 real minutes
		self.assertEqual(first[1] - first[0], timedelta(minutes=60))
		self.assertEqual(local_times(z, pairs), ["01:00", "01:30", "03:00"])

	def test_end_of_day_window_reaches_midnight(self):
		s = sched("Europe/Berlin", ("Saturday", (22, 0), (23, 59)))
		got = local_times("Europe/Berlin", av.day_starts(s, date(2027, 3, 27), MIN30, MIN30))
		self.assertEqual(got[-1], "23:30")
		self.assertEqual(len(got), 4)

	def test_closed_override_removes_every_slot_of_the_date(self):
		s = sched("UTC", ("Monday", (9, 0), (17, 0)), overrides=[(date(2027, 1, 11), date(2027, 1, 11), True, None, None)])
		self.assertEqual(av.day_starts(s, date(2027, 1, 11), MIN30, MIN30), [])
		self.assertTrue(av.day_starts(s, date(2027, 1, 18), MIN30, MIN30))

	def test_closed_override_range_and_available_override(self):
		s = sched(
			"UTC",
			("Monday", (9, 0), (17, 0)),
			overrides=[
				(date(2027, 1, 11), date(2027, 1, 12), True, None, None),
				(date(2027, 1, 18), date(2027, 1, 18), False, time(10, 0), time(11, 0)),
				(date(2027, 1, 18), date(2027, 1, 18), False, time(15, 0), time(16, 0)),
				(date(2027, 1, 16), date(2027, 1, 16), False, time(10, 0), time(11, 0)),  # a Saturday opened
			],
		)
		self.assertEqual(av.day_starts(s, date(2027, 1, 12), MIN30, MIN30), [])
		self.assertEqual(local_times("UTC", av.day_starts(s, date(2027, 1, 18), MIN30, MIN30)), ["10:00", "10:30", "15:00", "15:30"])
		self.assertEqual(local_times("UTC", av.day_starts(s, date(2027, 1, 16), MIN30, MIN30)), ["10:00", "10:30"])

	def test_utc_string_format(self):
		self.assertEqual(_tz.iso_z(datetime(2027, 3, 28, 7, 0)), "2027-03-28T07:00:00Z")
		self.assertEqual(_tz.to_dt("2027-03-28T07:00:00Z"), datetime(2027, 3, 28, 7, 0))
		self.assertEqual(_tz.zone("Not/AZone").key, "UTC")
