"""T-13: manage tokens (engine/tokens.py). Pure checks plus the lookups against the database.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_eng_tokens
"""

import hashlib
import re
from datetime import datetime, timedelta
from unittest import TestCase, mock

from benchpress_scheduler.engine import tokens


class TestTokensPure(TestCase):
	def test_token_shape_and_uniqueness(self):
		seen = {tokens.new_token() for _ in range(200)}
		self.assertEqual(len(seen), 200)
		for t in seen:
			self.assertEqual(len(t), 43)  # token_urlsafe(32)
			self.assertRegex(t, r"^[A-Za-z0-9_-]{43}$")

	def test_uses_token_urlsafe_32(self):
		with mock.patch("secrets.token_urlsafe", return_value="x" * 43) as m:
			self.assertEqual(tokens.new_token(), "x" * 43)
		m.assert_called_once_with(32)

	def test_hash_is_sha256_hex(self):
		t = tokens.new_token()
		self.assertEqual(tokens.hash_token(t), hashlib.sha256(t.encode()).hexdigest())
		self.assertRegex(tokens.hash_token(t), r"^[0-9a-f]{64}$")

	def test_matches_uses_compare_digest(self):
		t = tokens.new_token()
		with mock.patch("hmac.compare_digest", wraps=__import__("hmac").compare_digest) as cd:
			self.assertTrue(tokens.matches(t, tokens.hash_token(t)))
			self.assertFalse(tokens.matches(tokens.new_token(), tokens.hash_token(t)))
		self.assertGreaterEqual(cd.call_count, 2)

	def test_matches_rejects_empty(self):
		self.assertFalse(tokens.matches("", None))
		self.assertFalse(tokens.matches("abc", ""))
		self.assertFalse(tokens.matches(None, "abc"))  # type: ignore[arg-type]
		self.assertFalse(tokens.matches_hash(None, "a"))

	def test_expiry_is_seven_days_after_the_end(self):
		end = datetime(2027, 1, 5, 10, 30)
		self.assertEqual(tokens.expiry_for(end), end + timedelta(days=7))

	def test_grace_is_ten_minutes(self):
		self.assertEqual(tokens.RESCHEDULE_GRACE, timedelta(minutes=10))

	def test_malformed_token_makes_no_database_call(self):
		with mock.patch("frappe.db.get_value", side_effect=AssertionError("db call")):
			self.assertIsNone(tokens.find_current("short"))
			self.assertIsNone(tokens.find_current("!" * 43))
			self.assertIsNone(tokens.find_previous("short", "key"))
			self.assertIsNone(tokens.find_previous(tokens.new_token(), ""))
