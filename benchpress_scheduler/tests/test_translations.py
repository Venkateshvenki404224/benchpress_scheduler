"""Issue #27: this app's translations reach the page as `window["__messages"]`, read here from the rendered HTML.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_translations

Translations are temporary Translation records with a value nothing else can produce. No System Settings value is
changed. Each record, user and session is removed by addCleanup, which also runs when a test fails.
"""

import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import frappe
from frappe.auth import CookieManager, LoginManager
from frappe.core.doctype.translation.translation import clear_user_translation_cache
from frappe.sessions import delete_session
from frappe.tests import IntegrationTestCase
from frappe.tests.test_api import make_request
from frappe.utils import get_test_client, set_request

from benchpress_scheduler import i18n
from benchpress_scheduler.tests.test_default_accent import _boot, _render

# in locale/main.pot, and not translated by Frappe itself
TEXT = "Try the next month."


def _temporary_pot(test: IntegrationTestCase, content: str | None) -> None:
	"""Point i18n at a POT file holding `content` for one test; None means the file is missing."""
	folder = TemporaryDirectory()
	test.addCleanup(folder.cleanup)
	path = Path(folder.name) / "main.pot"
	if content is not None:
		path.write_text(content)
	patcher = mock.patch.object(i18n, "get_pot_path", return_value=path)
	patcher.start()
	test.addCleanup(patcher.stop)


class _TranslationCase(IntegrationTestCase):
	def setUp(self):
		i18n.get_pot_keys.cache_clear()
		self.addCleanup(i18n.get_pot_keys.cache_clear)
		self.addCleanup(self._end_request)
		frappe.set_user("Administrator")

	def _end_request(self):
		frappe.set_user("Administrator")
		frappe.local.request = None

	def _translate(self, language: str, source: str, context: str | None = None) -> str:
		value = f"bps-i18n-{frappe.generate_hash(length=10)}"
		doc = frappe.get_doc(
			{
				"doctype": "Translation",
				"language": language,
				"source_text": source,
				"context": context,
				"translated_text": value,
			}
		).insert(ignore_permissions=True)
		self.addCleanup(self._remove_translation, doc.name, language)
		return value

	def _remove_translation(self, name: str, language: str):
		frappe.set_user("Administrator")
		frappe.delete_doc("Translation", name, force=True, ignore_permissions=True, delete_permanently=True)
		frappe.db.commit()  # nosemgrep - a page render or the request test may have committed the record
		clear_user_translation_cache(language)


class TestTranslations(_TranslationCase):
	def _guest_book(self) -> str:
		"""/book as a visitor of a German site (`site_lang` is replaced: System Settings is not changed)."""
		frappe.set_user("Guest")
		with mock.patch("benchpress_scheduler.www.book.site_lang", return_value="de"):
			status, html = _render("/book")
		self.assertEqual(status, 200)
		return html

	def test_a_translation_record_reaches_the_booking_page(self):
		value = self._translate("de", TEXT)
		self.assertEqual(_boot(self._guest_book(), "__messages").get(TEXT), value)

	def test_a_record_for_text_outside_the_app_is_not_sent(self):
		ours = self._translate("de", TEXT)
		source = f"Not a text of this app {frappe.generate_hash(length=10)}"
		theirs = self._translate("de", source)
		html = self._guest_book()
		messages = _boot(html, "__messages")
		self.assertEqual(messages.get(TEXT), ours)  # the dictionary is filled, so the absence below means something
		self.assertNotIn(source, messages)
		self.assertNotIn(theirs, html)

	def test_a_translation_cannot_break_out_of_the_script(self):
		# Translation.validate sanitises records, so a hostile value from a translation file is put in directly
		hostile = "</script><script>window.bpsBroken=1</script>"
		with mock.patch.object(i18n, "get_all_translations", return_value={TEXT: hostile}):
			html = self._guest_book()
		self.assertNotIn(hostile, html)
		self.assertNotIn("<script>window.bpsBroken", html)
		self.assertEqual(_boot(html, "__messages"), {TEXT: hostile})

	def test_a_missing_pot_file_still_renders_the_page(self):
		value = self._translate("de", TEXT)
		_temporary_pot(self, None)
		html = self._guest_book()
		self.assertEqual(_boot(html, "__messages"), {})
		self.assertEqual(_boot(html)["kind"], "guest")
		self.assertNotIn(value, html)

	def test_a_context_entry_arrives_as_text_and_context(self):
		_temporary_pot(self, 'msgid ""\nmsgstr ""\n\nmsgctxt "verb"\nmsgid "Book"\nmsgstr ""\n')
		value = self._translate("de", "Book", context="verb")
		self.assertEqual(_boot(self._guest_book(), "__messages"), {"Book:verb": value})

	def test_a_text_with_a_context_falls_back_to_its_plain_translation(self):
		_temporary_pot(self, 'msgid ""\nmsgstr ""\n\nmsgctxt "verb"\nmsgid "Book"\nmsgstr ""\n')
		value = self._translate("de", "Book")
		self.assertEqual(_boot(self._guest_book(), "__messages"), {"Book": value})

	def test_a_plural_entry_is_left_out(self):
		_temporary_pot(
			self,
			'msgid ""\nmsgstr ""\n\nmsgid "Save"\nmsgstr ""\n\n'
			'msgid "{0} day"\nmsgid_plural "{0} days"\nmsgstr[0] ""\nmsgstr[1] ""\n',
		)
		self.assertEqual(i18n.get_pot_keys(), {"Save"})

	def test_frappe_loads_the_page_language_not_the_visitors(self):
		"""Before 16.68 Frappe caches country names in `frappe.local.lang` under the language it was asked for."""
		seen = []

		def load(lang):
			seen.append((lang, frappe.local.lang))
			return {}

		with (
			mock.patch.object(frappe.local, "lang", "fr"),
			mock.patch.object(i18n, "get_all_translations", side_effect=load),
		):
			i18n.get_messages("de")
			self.assertEqual(frappe.local.lang, "fr")
		self.assertEqual(seen, [("de", "de")])


class TestTranslationsOverARequest(_TranslationCase):
	"""A real signed-in request: only there does Frappe set the person's language (frappe.set_user does not)."""

	def _host(self, language: str) -> str:
		email = f"bps.i18n.{frappe.generate_hash(length=10)}@example.com"
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": "Translation",
				"language": language,
				"send_welcome_email": 0,
				"roles": [{"role": "Scheduler Host"}],
			}
		).insert(ignore_permissions=True)
		self.addCleanup(self._remove_user, email)
		return email

	def _remove_user(self, email: str):
		frappe.set_user("Administrator")
		for contact in frappe.get_all("Contact", filters={"user": email}, pluck="name"):
			frappe.delete_doc("Contact", contact, force=True, ignore_permissions=True, delete_permanently=True)
		frappe.delete_doc("User", email, force=True, ignore_permissions=True, delete_permanently=True)
		frappe.db.delete("Activity Log", {"user": email})
		frappe.db.delete("Deleted Document", {"deleted_name": email})  # its Notification Settings
		frappe.db.commit()  # nosemgrep

	def _sign_in(self, email: str) -> str:
		"""A new session, made as FrappeAPITestCase.sid makes Administrator's. It commits."""
		with mock.patch.object(frappe.local, "request", None, create=True):
			set_request(path="/")
			frappe.local.cookie_manager = CookieManager()
			frappe.local.login_manager = LoginManager()
			frappe.local.login_manager.login_as(email)
			sid = frappe.session.sid
		self.addCleanup(delete_session, sid)
		frappe.set_user("Administrator")
		return sid

	def _get(self, path: str, sid: str) -> str:
		client = get_test_client()
		response = make_request(target=client.get, args=(path,), kwargs={"query_string": {"sid": sid}})
		self.assertEqual(response.status_code, 200, path)
		return response.get_data(as_text=True)

	def test_a_host_reads_their_own_language_and_the_booking_page_the_sites(self):
		site = frappe.get_system_settings("language") or "en"
		own = "fr" if site.startswith("de") else "de"
		email = self._host(own)
		value = self._translate(own, TEXT)
		sid = self._sign_in(email)
		frappe.db.commit()  # nosemgrep - the request has its own connection; all of it is removed by the cleanups

		html = self._get("/scheduler", sid)
		self.assertIn(f'<html lang="{own}">', html)
		self.assertEqual(_boot(html)["user"], email)
		self.assertEqual(_boot(html, "__messages").get(TEXT), value)

		html = self._get("/book", sid)
		self.assertIn(f'<html lang="{site}">', html)
		self.assertEqual(_boot(html)["lang"], site)
		self.assertNotIn(value, html)

	def test_a_language_the_host_saves_is_on_the_next_page_of_the_same_session(self):
		site = frappe.get_system_settings("language") or "en"
		old, new = [code for code in ("de", "fr", "es") if not site.startswith(code)][:2]
		email = self._host(old)
		# saving a language also writes the person's date and number defaults
		self.addCleanup(frappe.db.delete, "DefaultValue", {"parent": email})
		old_value, new_value = self._translate(old, TEXT), self._translate(new, TEXT)
		sid = self._sign_in(email)
		frappe.db.commit()  # nosemgrep - the request has its own connection; all of it is removed by the cleanups

		html = self._get("/scheduler", sid)
		self.assertIn(f'<html lang="{old}">', html)
		self.assertEqual(_boot(html, "__messages").get(TEXT), old_value)

		token = re.search(r'window\["csrf_token"\]\s*=\s*"([^"]+)"', html).group(1)
		client = get_test_client()
		response = make_request(
			target=client.post,
			args=("/api/method/frappe.client.set_value",),
			kwargs={
				"json": {"doctype": "User", "name": email, "fieldname": {"language": new}, "sid": sid},
				"headers": {"X-Frappe-CSRF-Token": token},
			},
		)
		self.assertEqual(response.status_code, 200, response.get_data(as_text=True))

		html = self._get("/scheduler", sid)
		self.assertIn(f'<html lang="{new}">', html)
		self.assertEqual(_boot(html)["lang"], new)
		self.assertEqual(_boot(html, "__messages").get(TEXT), new_value)
		self.assertNotIn(old_value, html)
