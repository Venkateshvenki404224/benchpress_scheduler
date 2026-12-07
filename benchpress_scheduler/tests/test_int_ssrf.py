import socket
import unittest

import requests

from benchpress_scheduler.integrations import ssrf
from benchpress_scheduler.integrations.base import ProviderError
from benchpress_scheduler.tests.fixtures.local_server import LocalServer


def fake_resolver(mapping):
	"""getaddrinfo stand-in: mapping host -> address or list of addresses. No DNS is used."""

	def resolve(host, port, **kw):
		value = mapping[host]
		values = value if isinstance(value, list) else [value]
		return [
			(socket.AF_INET6 if ":" in v else socket.AF_INET, socket.SOCK_STREAM, 6, "", (v, port))
			for v in values
		]

	return resolve


class TestCheckUrl(unittest.TestCase):
	def check(self, url, dev=False, mapping=None):
		return ssrf.check_url(url, allow_local=dev, resolver=fake_resolver(mapping or {}))

	def test_literal_blocked_in_production(self):
		for url in (
			"http://169.254.169.254/latest/meta-data",
			"http://127.0.0.1/",
			"http://[::1]/",
			"http://10.0.0.1/",
			"http://192.168.1.5/",
			"http://172.16.0.1/",
			"http://0.0.0.0/",
			"http://100.64.0.1/",  # CGNAT
			"http://[::ffff:127.0.0.1]/",
			"http://[fe80::1]/",
		):
			with self.subTest(url=url), self.assertRaises(ssrf.BlockedURL):
				ssrf.check_url(url, allow_local=False, resolver=fake_resolver({}))

	def test_name_resolving_to_private_blocked(self):
		with self.assertRaises(ssrf.BlockedURL):
			self.check("https://hooks.example.com/x", mapping={"hooks.example.com": "10.0.0.1"})

	def test_any_bad_address_blocks(self):
		with self.assertRaises(ssrf.BlockedURL):
			self.check("https://hooks.example.com/x", mapping={"hooks.example.com": ["93.184.216.34", "10.0.0.1"]})

	def test_public_passes(self):
		t = self.check("https://hooks.example.com:8443/x", mapping={"hooks.example.com": "93.184.216.34"})
		self.assertEqual((t.host, t.port, t.ip), ("hooks.example.com", 8443, "93.184.216.34"))

	def test_local_addresses_need_developer_mode_and_the_site_flag(self):
		"""SEC-13: the relaxation is keyed on scheduler_allow_local_webhooks, not on developer mode alone."""
		import frappe
		from unittest import mock

		for conf, expected in (
			({"developer_mode": 1, "scheduler_allow_local_webhooks": 1}, True),
			({"developer_mode": 1, "scheduler_allow_local_webhooks": 0}, False),
			({"developer_mode": 0, "scheduler_allow_local_webhooks": 1}, False),
			({"developer_mode": 0, "scheduler_allow_local_webhooks": 0}, False),
		):
			with mock.patch.dict(frappe.conf, conf):
				self.assertEqual(ssrf.local_allowed(), expected, conf)
				resolver = fake_resolver({"hook.example.test": ["127.0.0.1"]})
				if expected:
					self.assertEqual(ssrf.check_url("http://hook.example.test/x", resolver=resolver).ip, "127.0.0.1")
				else:
					with self.assertRaises(ssrf.BlockedURL):
						ssrf.check_url("http://hook.example.test/x", resolver=resolver)

	def test_developer_mode_allows_loopback_and_rfc1918(self):
		for url in ("http://127.0.0.1:9000/", "http://[::1]/", "http://10.0.0.1/", "http://192.168.0.2/", "http://172.20.0.3/"):
			with self.subTest(url=url):
				self.check(url, dev=True)
		self.check("http://svc.internal/", dev=True, mapping={"svc.internal": "10.0.0.1"})

	def test_link_local_never_passes(self):
		for dev in (False, True):
			for url in ("http://169.254.169.254/", "http://169.254.1.1/", "http://[fe80::1]/", "http://[fd00:ec2::254]/"):
				with self.subTest(url=url, dev=dev), self.assertRaises(ssrf.BlockedURL):
					self.check(url, dev=dev)
		with self.assertRaises(ssrf.BlockedURL):
			self.check("http://metadata.example.com/", dev=True, mapping={"metadata.example.com": "169.254.169.254"})

	def test_developer_mode_does_not_allow_other_non_global(self):
		for url in ("http://100.64.0.1/", "http://0.0.0.0/", "http://224.0.0.1/"):
			with self.subTest(url=url), self.assertRaises(ssrf.BlockedURL):
				self.check(url, dev=True)

	def test_scheme_userinfo_and_host_rules(self):
		for url in ("ftp://example.com/", "file:///etc/passwd", "http://user:pw@example.com/", "http:///x", "", "http://[bad/"):
			with self.subTest(url=url), self.assertRaises(ssrf.BlockedURL):
				self.check(url, mapping={"example.com": "93.184.216.34"})

	def test_unresolvable_blocked(self):
		def boom(*a, **k):
			raise socket.gaierror("no")

		with self.assertRaises(ssrf.BlockedURL):
			ssrf.check_url("https://nope.example.com/", allow_local=False, resolver=boom)

	def test_blocked_is_a_provider_error(self):
		with self.assertRaises(ProviderError) as ctx:
			self.check("http://127.0.0.1/")
		self.assertEqual(ctx.exception.code, "blocked_url")
		self.assertFalse(ctx.exception.retryable)


class TestPinned(unittest.TestCase):
	def test_rebinding_connects_to_checked_ip_with_original_host(self):
		"""The name resolves to loopback for the check; later lookups would say 169.254.169.254.

		The call must reach the checked loopback server and must not resolve again.
		"""
		calls = []

		def rebinding(host, port, **kw):
			calls.append(host)
			addr = "127.0.0.1" if len(calls) == 1 else "169.254.169.254"
			return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (addr, port))]

		with LocalServer() as server:
			resp = ssrf.safe_request(
				"POST",
				f"http://hooks.example.com:{server.port}/hook?x=1",
				allow_local=True,
				resolver=rebinding,
				data=b"payload",
			)
		self.assertEqual(resp.status_code, 200)
		self.assertEqual(calls, ["hooks.example.com"])
		self.assertEqual(server.seen[0]["host"], f"hooks.example.com:{server.port}")
		self.assertEqual(server.seen[0]["path"], "/hook?x=1")
		self.assertEqual(server.seen[0]["body"], b"payload")

	def test_rebinding_answer_blocked_at_check_time(self):
		"""If the name resolves to a bad address at check time, nothing is sent."""
		with LocalServer() as server, self.assertRaises(ssrf.BlockedURL):
			ssrf.safe_request(
				"POST",
				f"http://hooks.example.com:{server.port}/",
				allow_local=True,
				resolver=fake_resolver({"hooks.example.com": "169.254.169.254"}),
			)
		self.assertEqual(server.seen, [])

	def test_tls_uses_original_hostname_for_sni_and_certificate(self):
		with LocalServer(tls_hostname="hooks.example.com") as server:
			resolver = fake_resolver({"hooks.example.com": "127.0.0.1"})
			resp = ssrf.safe_request(
				"POST",
				f"https://hooks.example.com:{server.port}/h",
				allow_local=True,
				resolver=resolver,
				verify=server.cert_path,
				data=b"x",
			)
			self.assertEqual(resp.status_code, 200)
			self.assertIn("hooks.example.com", server.sni)
			self.assertEqual(server.seen[0]["host"], f"hooks.example.com:{server.port}")

	def test_tls_certificate_for_another_name_is_rejected(self):
		with LocalServer(tls_hostname="other.example.com") as server:
			with self.assertRaises(ProviderError) as ctx:
				ssrf.safe_request(
					"POST",
					f"https://hooks.example.com:{server.port}/h",
					allow_local=True,
					resolver=fake_resolver({"hooks.example.com": "127.0.0.1"}),
					verify=server.cert_path,
					data=b"x",
				)
			self.assertEqual(ctx.exception.code, "network_error")

	def test_redirects_are_not_followed(self):
		with LocalServer(responses=[(302, {"Location": "http://169.254.169.254/"})]) as server:
			resp = ssrf.safe_request(
				"POST",
				f"http://hooks.example.com:{server.port}/",
				allow_local=True,
				resolver=fake_resolver({"hooks.example.com": "127.0.0.1"}),
				raise_for_status=False,
			)
		self.assertEqual(resp.status_code, 302)
		self.assertEqual(len(server.seen), 1)

	def test_adapter_pool_settings(self):
		adapter = ssrf.PinnedAdapter("hooks.example.com", "127.0.0.1")
		kw = adapter.poolmanager.connection_pool_kw
		self.assertEqual(kw["server_hostname"], "hooks.example.com")
		self.assertEqual(kw["assert_hostname"], "hooks.example.com")
		self.assertIsInstance(requests.Session(), requests.Session)
