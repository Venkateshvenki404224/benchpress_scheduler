"""T-47: Track Changes must not leak secrets into Version rows; the daily purge keeps the right rows.

Run: bench --site scheduler.localhost run-tests --app benchpress_scheduler --module benchpress_scheduler.tests.test_int_audit
No network. Fake secrets only.
"""

from datetime import timedelta

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.jobs import tasks
from benchpress_scheduler.tests.test_int_jobs import JobCase, now

CLIENT_SECRET_1 = "FAKE-zoho-client-secret-AAA111"
CLIENT_SECRET_2 = "FAKE-zoho-client-secret-BBB222"
HOOK_SECRET_1 = "FAKE-webhook-secret-CCC333"
HOOK_SECRET_2 = "FAKE-webhook-secret-DDD444"
TRACKED = [
	"Scheduler Settings", "Scheduler Branding", "Scheduler Team", "Scheduler Event Type", "Scheduler Webhook",
]


def version_text(doctype, docname):
	rows = frappe.get_all("Version", filters={"ref_doctype": doctype, "docname": docname}, fields=["data"])
	return "\n".join(r.data or "" for r in rows)


class TestTrackChanges(IntegrationTestCase):
	def test_track_changes_flags(self):
		for dt in TRACKED:
			self.assertTrue(frappe.get_meta(dt).track_changes, dt)

	def test_webhook_secret_not_in_version(self):
		frappe.set_user("Administrator")
		doc = frappe.get_doc({
			"doctype": "Scheduler Webhook", "url": "https://hooks.example.com/t47", "scope": "Workspace",
			"is_active": 1, "secret": HOOK_SECRET_1, "events": [{"event": "booking.created"}],
		}).insert(ignore_permissions=True)
		self.addCleanup(lambda: (frappe.delete_doc("Scheduler Webhook", doc.name, force=True, ignore_permissions=True), frappe.db.commit()))  # nosemgrep
		doc.reload()
		doc.secret = HOOK_SECRET_2
		doc.url = "https://hooks.example.com/t47b"
		doc.save(ignore_permissions=True, ignore_version=False)
		frappe.db.commit()  # nosemgrep
		text = version_text("Scheduler Webhook", doc.name)
		self.assertIn("t47b", text)  # the change itself is tracked
		self.assertIn("url", text)
		for s in (HOOK_SECRET_1, HOOK_SECRET_2):
			self.assertNotIn(s, text)
			self.assertNotIn(s, "\n".join(frappe.get_all("Version", pluck="data", limit=500) or []))

	def test_client_secret_not_in_version(self):
		frappe.set_user("Administrator")
		doc = frappe.get_doc("Scheduler Integration Settings")
		old = doc.get_password("zoho_client_secret", raise_exception=False)
		old_dc = doc.zoho_dc
		self.addCleanup(lambda: (self._restore(old, old_dc),))
		doc.zoho_client_secret = CLIENT_SECRET_1
		doc.save(ignore_permissions=True, ignore_version=False)
		doc.reload()
		doc.zoho_client_secret = CLIENT_SECRET_2
		new_dc = "eu" if old_dc != "eu" else "com"
		doc.zoho_dc = new_dc
		doc.save(ignore_permissions=True, ignore_version=False)
		frappe.db.commit()  # nosemgrep
		text = version_text("Scheduler Integration Settings", "Scheduler Integration Settings")
		all_text = "\n".join(frappe.get_all("Version", pluck="data", limit=500) or [])
		self.assertIn("zoho_dc", text)  # versions are written, so the absence below means something
		for s in (CLIENT_SECRET_1, CLIENT_SECRET_2):
			self.assertNotIn(s, text)
			self.assertNotIn(s, all_text)

	def _restore(self, old, dc):
		doc = frappe.get_doc("Scheduler Integration Settings")
		doc.zoho_client_secret = old or ""
		doc.zoho_dc = dc
		doc.save(ignore_permissions=True, ignore_version=True)
		frappe.db.commit()  # nosemgrep


class TestDailyPurge(JobCase):
	def test_purge_deletes_only_rows_older_than_retention(self):
		days = int(frappe.db.get_single_value("Scheduler Settings", "log_retention_days") or 90)
		old = self.make_job(status="Sent")
		edge_new = self.make_job(status="Dead")
		fresh = self.make_job(status="Failed")
		queued_old = self.make_job(status="Queued")
		frappe.db.set_value("Scheduler Job", old, "modified", now() - timedelta(days=days + 1), update_modified=False)
		frappe.db.set_value("Scheduler Job", queued_old, "modified", now() - timedelta(days=days + 5), update_modified=False)
		frappe.db.set_value("Scheduler Job", edge_new, "modified", now() - timedelta(days=days - 1), update_modified=False)
		frappe.db.commit()  # nosemgrep
		tasks.purge()
		self.assertFalse(frappe.db.exists("Scheduler Job", old))
		self.assertTrue(frappe.db.exists("Scheduler Job", edge_new))
		self.assertTrue(frappe.db.exists("Scheduler Job", fresh))
		# unfinished work is never purged, however old
		self.assertTrue(frappe.db.exists("Scheduler Job", queued_old))

	def test_retention_setting_is_honoured(self):
		old_val = frappe.db.get_single_value("Scheduler Settings", "log_retention_days")
		self.addCleanup(lambda: (frappe.db.set_single_value("Scheduler Settings", "log_retention_days", old_val), frappe.db.commit()))  # nosemgrep
		frappe.db.set_single_value("Scheduler Settings", "log_retention_days", 7)
		a = self.make_job(status="Sent")
		b = self.make_job(status="Sent")
		frappe.db.set_value("Scheduler Job", a, "modified", now() - timedelta(days=8), update_modified=False)
		frappe.db.set_value("Scheduler Job", b, "modified", now() - timedelta(days=6), update_modified=False)
		frappe.db.commit()  # nosemgrep
		tasks.purge()
		self.assertFalse(frappe.db.exists("Scheduler Job", a))
		self.assertTrue(frappe.db.exists("Scheduler Job", b))
