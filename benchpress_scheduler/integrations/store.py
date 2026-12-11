"""Writes the API layer may not do itself (plan 8.2): every caller has already checked the role or ownership."""

from __future__ import annotations

import frappe


def save_doc(doc, insert: bool = False) -> None:
	"""Save a settings single, connection or webhook row. The api caller checked admin / own-row first."""
	doc.flags.ignore_permissions = True  # plan 8.2: guarded by the caller's admin or own-row check
	doc.insert() if insert else doc.save()


def delete_webhook(name: str) -> None:
	"""Delete a subscription after the admin check; its queued jobs are skipped, finished ones keep their history."""
	frappe.db.set_value(
		"Scheduler Job",
		{"webhook": name, "status": ("in", ("Queued", "Retrying"))},
		{"status": "Skipped", "reason": "The subscription was deleted."},
	)
	frappe.db.set_value("Scheduler Job", {"webhook": name}, "webhook", None)
	frappe.delete_doc("Scheduler Webhook", name, ignore_permissions=True, force=True)  # plan 8.2: admin checked by the caller
