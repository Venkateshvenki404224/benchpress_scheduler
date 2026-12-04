import hashlib
import hmac
import unittest

from benchpress_scheduler.integrations import signing


class TestSigning(unittest.TestCase):
	secret = "FAKE-WEBHOOK-SECRET"
	body = b'{"version": 1, "type": "booking.created"}'

	def test_sign_format_and_value(self):
		header = signing.sign(self.secret, self.body, 1_800_000_000)
		expected = hmac.new(
			self.secret.encode(), b"1800000000." + self.body, hashlib.sha256
		).hexdigest()
		self.assertEqual(header, f"t=1800000000,v1={expected}")

	def test_sign_defaults_to_now(self):
		header = signing.sign(self.secret, self.body)
		self.assertTrue(header.startswith("t="))
		self.assertTrue(signing.verify(self.secret, self.body, header))

	def test_str_body_equals_bytes_body(self):
		self.assertEqual(signing.sign("s", "abc", 5), signing.sign("s", b"abc", 5))

	def test_verify_accepts_fresh(self):
		header = signing.sign(self.secret, self.body, 1000)
		self.assertTrue(signing.verify(self.secret, self.body, header, now=1000 + 180))

	def test_verify_rejects_older_than_180_seconds(self):
		header = signing.sign(self.secret, self.body, 1000)
		self.assertFalse(signing.verify(self.secret, self.body, header, now=1000 + 181))

	def test_verify_rejects_far_future(self):
		header = signing.sign(self.secret, self.body, 5000)
		self.assertFalse(signing.verify(self.secret, self.body, header, now=1000))

	def test_verify_rejects_tampering(self):
		header = signing.sign(self.secret, self.body, 1000)
		self.assertFalse(signing.verify(self.secret, self.body + b" ", header, now=1000))
		self.assertFalse(signing.verify("other", self.body, header, now=1000))

	def test_verify_rejects_malformed(self):
		for bad in ("", "garbage", "t=abc,v1=00", "t=1000", "v1=00", None):
			self.assertFalse(signing.verify(self.secret, self.body, bad, now=1000), bad)

	def test_changed_timestamp_breaks_signature(self):
		header = signing.sign(self.secret, self.body, 1000)
		forged = header.replace("t=1000", "t=1100")
		self.assertFalse(signing.verify(self.secret, self.body, forged, now=1100))

	def test_rotation_accepts_any_v1(self):
		good = signing.sign(self.secret, self.body, 1000).split(",v1=")[1]
		header = f"t=1000,v1={'0' * 64},v1={good}"
		self.assertTrue(signing.verify(self.secret, self.body, header, now=1000))
