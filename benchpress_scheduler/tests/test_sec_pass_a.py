"""Security pass A (docs/prod-readiness 10-security.md): the findings that need no fixture world.

Run: bench --site <site> run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_sec_pass_a
The findings with a world of users and bookings are tested next to the code they change (test_api_host,
test_qa_demo, test_int_google, test_int_zoho_oauth, test_int_webhooks, test_api_public, test_int_mail)."""

import re
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.engine import booking as eng
from benchpress_scheduler.engine.validation import plain

APP_DIR = Path(__file__).resolve().parents[1]


class TestSec06Markup(IntegrationTestCase):
	"""SEC-06: stored text never keeps markup, even an unclosed tag that the tag pattern cannot match."""

	PROBES = (
		"<img src=x onerror=alert(1)//",
		"Bob <svg onload=alert(1)//",
		"<b>bold</b> <i>x",
		"a > b and c < d",
		"<<script>>alert(1)<</script>>",
	)

	def test_plain_removes_every_angle_bracket(self):
		for probe in self.PROBES:
			for multiline in (False, True):
				out = plain(probe, 500, "Title", multiline=multiline)
				self.assertNotIn("<", out, probe)
				self.assertNotIn(">", out, probe)
		self.assertEqual(plain("<b>Demo</b> call", 140, "Title"), "Demo call")
		self.assertEqual(plain("<img src=x onerror=alert(1)//", 140, "Title"), "img src=x onerror=alert(1)//")  # text only

	def test_guest_name_cleaner_removes_every_angle_bracket(self):
		for probe in self.PROBES:
			out = eng._clean_name(probe)
			self.assertNotIn("<", out, probe)
			self.assertNotIn(">", out, probe)
		self.assertEqual(eng._clean_name("Bob <svg onload=alert(1)//"), "Bob svg onload=alert(1)//")
		self.assertEqual(eng._clean_name(" Asha\r\n <b>Demo</b> "), "Asha Demo")

	def test_every_mail_template_variable_is_escaped(self):
		"""Frappe's render_template does not autoescape, so every `{{ }}` in a mail template ends with `|e`. The few
		exceptions are named here: a URL block escaped where it is used, HTML the template itself built, a literal."""
		allowed = {
			"booking_url",  # inside {% block button_url %}: base.html prints it as {{ button_url|e }}
			"booking.join_url",
			"book_again_url",
			"content",  # wrapper.html: the body rendered (and escaped) by the templates above
			"caller()",  # base.html macro body, escaped by its caller
			"links_html",  # base.html: the links block, built by the template from escaped values
			"'0' if last else '14px'",  # a literal
		}
		offenders = []
		for path in sorted((APP_DIR / "notify" / "templates").glob("*.html")):
			for expr in re.findall(r"{{-?\s*(.*?)\s*-?}}", path.read_text(), flags=re.S):
				escaped = re.search(r"\|\s*e\s*$", expr) or re.fullmatch(r"[\w.]+\|e if [\w.]+ else '[^'{}<>]*'", expr)
				if escaped or expr in allowed:
					continue
				offenders.append(f"{path.name}: {{{{ {expr} }}}}")
		self.assertEqual(offenders, [])
		# the URL blocks really are escaped where base.html prints them
		base = (APP_DIR / "notify" / "templates" / "base.html").read_text()
		self.assertIn('href="{{ button_url|e }}"', base)
