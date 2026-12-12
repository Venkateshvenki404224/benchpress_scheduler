"""T-23 (EML-12, NF-PRF-05): static checks on every mail as it ships, through the renderer qa uses.

Run this module alone and it also runs the mail token dict test (T-21), the multipart test (T-21) and the brand
vector test (T-22), so one command checks the mail:

	bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_mail_render

In the full app run those three run once, in their own modules (load_tests below adds them only when this module is
the one named by --module). Every mail module: MAIL_MODULES.

The render set is demo/tools.mail_render_set(): every kind for both audiences and the variants a booking can take,
for four brands (default, one with a logo, #0F8C80, #F59E0B), each through notify/mail.render and Frappe's
get_formatted_html (Premailer), plus the same HTML with its <style> blocks removed.
"""

import json
import os
import re
import sys
import tempfile

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.demo import tools
from benchpress_scheduler.tests.test_mail_layout import HOSTILE

MAIL_MODULES = (
	"benchpress_scheduler.tests.test_mail_layout",
	"benchpress_scheduler.tests.test_mail_brand",
	"benchpress_scheduler.tests.test_mail_copy",
	"benchpress_scheduler.tests.test_mail_render",
)
# (module, class, test) run with this module when it is run on its own (T-23 acceptance 4)
INCLUDED = (
	("benchpress_scheduler.tests.test_mail_layout", "TestLayoutFiles", "test_token_dict_matches_tokens_css_within_one_step"),
	("benchpress_scheduler.tests.test_mail_layout", "TestBookingMailPipeline", "test_the_queued_mail_is_multipart_alternative_with_the_written_twin"),
	("benchpress_scheduler.tests.test_mail_brand", "TestBrandPalette", "test_every_shared_vector_gives_the_colours_of_brand_js"),
)
BRANDS = ("default", "logo", "teal", "amber")
BANNED_WORDS = re.compile(r"selfmade|\bSNA\b|ninja|\blabs\b|nylas|calendly|hallmark|vristo", re.I)


def run_alone():
	"""True when `run-tests --module <this module>` started the process."""
	argv = sys.argv
	return any(a == "--module" and i + 1 < len(argv) and argv[i + 1] == __name__ for i, a in enumerate(argv)) or (
		f"--module={__name__}" in argv
	)


def load_tests(loader, standard_tests, pattern):
	if run_alone():
		import importlib

		for module, cls, test in INCLUDED:
			standard_tests.addTest(getattr(importlib.import_module(module), cls)(test))
	return standard_tests


def hostile_context(kind, audience, brand_input):
	"""A context with a hostile value in every text field (the check of qa/shots/mail/render_mail.py:48-55)."""
	ctx = tools.mail_context(kind, audience, dict(brand_input, name=HOSTILE, footer_text=HOSTILE))
	ctx["subject"] = HOSTILE
	if kind == "calendar_reconnect":
		ctx.update(provider=HOSTILE, host_name=HOSTILE)
		return ctx
	ctx["booking"] = dict(ctx["booking"], event_title=HOSTILE, location_text=HOSTILE)
	ctx.update(host_names=HOSTILE, when_text=HOSTILE, day_text=HOSTILE, time_text=HOSTILE, start_text=HOSTILE,
		where_text=HOSTILE, old_when_text=HOSTILE, reason=HOSTILE, who_cancelled=HOSTILE, relative=HOSTILE,
		short_time=HOSTILE)
	if audience == "host":
		ctx.update(invitee={"name": HOSTILE, "email": HOSTILE}, answers=[{"label": HOSTILE, "value": HOSTILE}])
	else:
		ctx["invitee_first_name"] = HOSTILE
	return ctx


class TestMailRenderSet(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.mails = tools.mail_render_set()

	def each_html(self):
		for m in self.mails:
			yield m, "html", m["html"]
			yield m, "nostyle", m["nostyle"]

	def test_every_kind_audience_and_brand_is_rendered(self):
		seen = {(m["brand"], m["kind"], m["audience"]) for m in self.mails if not m["variant"]}
		want = {(b, k, a) for b in BRANDS for k in tools.MAIL_KINDS for a in tools.mail_audiences(k)}
		self.assertEqual(seen, want)
		self.assertEqual(len({m["name"] for m in self.mails}), len(self.mails), "names are unique")
		for m in self.mails:
			self.assertTrue(m["html"].lstrip().lower().startswith("<!doctype html"), m["name"])
			self.assertTrue(m["text"].strip(), m["name"])
		# the four brands really differ: a default fill, two tenant colours and a logo
		fills = {m["brand"]: m["primary_color"] for m in self.mails}
		self.assertEqual(len({fills["default"], fills["teal"], fills["amber"]}), 3, fills)
		self.assertTrue(all('<img' in m["html"] for m in self.mails if m["brand"] == "logo"))
		self.assertFalse(any('<img' in m["html"] for m in self.mails if m["brand"] != "logo"))

	def test_every_html_is_under_102000_bytes(self):
		for m, part, html in self.each_html():
			size = len(html.encode("utf-8"))
			self.assertLess(size, tools.MAIL_SIZE_LIMIT, f"{m['name']} {part}: {size} bytes")

	def test_no_template_syntax_is_left(self):
		for m in self.mails:
			for part in ("html", "nostyle", "text", "subject"):
				self.assertNotIn("{{", m[part], f"{m['name']} {part}")
				self.assertNotIn("{%", m[part], f"{m['name']} {part}")

	def test_no_desk_link(self):
		for m in self.mails:
			for url in re.findall(r'href="([^"]*)"', m["html"]) + re.findall(r"https?://\S+", m["text"]):
				self.assertNotIn("/desk", url, m["name"])
				self.assertIsNone(re.search(r"^https?://[^/]+/app(/|$)", url), f"{m['name']}: {url}")
			self.assertNotIn("/desk", m["html"] + m["text"], m["name"])

	def test_lang_and_role_presentation_on_every_table(self):
		for m, part, html in self.each_html():
			where = f"{m['name']} {part}"
			self.assertRegex(html, r'<html\b[^>]*\blang="[a-z]{2}(-[A-Za-z]{2})?"', where)
			tables = re.findall(r"<table\b[^>]*>", html)
			self.assertTrue(tables, where)
			for tag in tables:
				self.assertIn('role="presentation"', tag, where)

	def test_the_no_style_pass_drops_only_the_style_blocks(self):
		for m in self.mails:
			self.assertTrue(re.search(r"(?i)<style\b", m["html"]), m["name"])
			self.assertIsNone(re.search(r"(?i)<style\b", m["nostyle"]), m["name"])
			self.assertEqual(re.sub(r"(?is)<style\b[^>]*>.*?</style\s*>", "", m["html"]), m["nostyle"])
			# the inlined styles carry the look without the block: the card, and the button fill where there is one
			self.assertIn('class="bp-card"', m["nostyle"])
			card = re.search(r'<table\b[^>]*class="bp-card"[^>]*style="([^"]*)"', m["nostyle"])
			self.assertTrue(card and "max-width:600px" in card.group(1), m["name"])
			cell = re.search(r'<td\b[^>]*class="[^"]*\bbp-btn-cell\b[^"]*"[^>]*>', m["nostyle"])
			if cell:
				self.assertIn(f"background-color:{m['primary_color']}".lower(), cell.group(0).lower(), m["name"])

	def test_no_product_or_tool_name_ships(self):
		for m in self.mails:
			for part in ("html", "text", "subject"):
				self.assertIsNone(BANNED_WORDS.search(m[part]), f"{m['name']} {part}: {BANNED_WORDS.search(m[part])}")

	def test_the_manage_link_is_in_no_host_copy(self):
		for m in self.mails:
			if m["audience"] == "host":
				self.assertNotIn("/book/r", m["html"] + m["text"], m["name"])


class TestMailRenderHostile(IntegrationTestCase):
	def test_no_unescaped_hostile_value_after_premailer(self):
		brands = tools.mail_brands()
		for brand_key in BRANDS:
			for kind in tools.MAIL_KINDS:
				for aud in tools.mail_audiences(kind):
					out = tools.mail_pipeline(kind, hostile_context(kind, aud, brands[brand_key]))
					where = f"{brand_key}/{kind}/{aud}"
					for part in ("html", "nostyle"):
						html = out[part]
						self.assertNotIn(HOSTILE, html, f"{where} {part}: UNESCAPED")
						self.assertNotIn("<script", html.lower(), f"{where} {part}: UNESCAPED")
						self.assertIn("&lt;script&gt;", html, where)
						self.assertNotIn("{{", html, where)
						self.assertLess(len(html.encode("utf-8")), tools.MAIL_SIZE_LIMIT, where)


class TestRenderMailsCommand(IntegrationTestCase):
	def test_render_mails_writes_html_no_style_text_and_the_index(self):
		with tempfile.TemporaryDirectory() as out:
			with open(os.path.join(out, "stale.html"), "w") as fh:
				fh.write("old")
			index = tools.render_mails(out_dir=out, quiet=True)
			names = set(os.listdir(out))
			self.assertNotIn("stale.html", names)
			with open(os.path.join(out, "index.json")) as fh:
				self.assertEqual(json.load(fh)["count"], index["count"])
			self.assertEqual(len(names), 3 * index["count"] + 1)
			self.assertEqual({e["brand"] for e in index["mails"]}, set(BRANDS))
			self.assertLess(index["largest_html_bytes"], tools.MAIL_SIZE_LIMIT)
			for e in index["mails"]:
				for key, fname in e["files"].items():
					path = os.path.join(out, fname)
					self.assertEqual(os.path.getsize(path), e["bytes"][key], fname)
			self.assertNotIn("logo_size", json.dumps(index["brands"]))

	def test_the_default_folder_is_app_mail_render_and_is_gitignored(self):
		app_root = os.path.dirname(frappe.get_app_path("benchpress_scheduler"))
		self.assertEqual(tools.mail_render_dir(), os.path.join(app_root, "_mail_render"))
		with open(os.path.join(app_root, ".gitignore")) as fh:
			self.assertIn("/_mail_render/", fh.read().split())

	def test_render_mails_is_not_whitelisted(self):
		for fn in (tools.render_mails, tools.mail_render_set, tools.mail_pipeline, tools.mail_context):
			self.assertNotIn(fn, frappe.whitelisted, fn.__name__)
			self.assertNotIn(getattr(fn, "__func__", fn), frappe.guest_methods)
