"""T-53 (CEO-R M6, finish review host 3): the reasons of Scheduler Job rows are written as short sentences.

The job handlers now write "The booking is not confirmed." where they wrote "booking is not confirmed". Rows written
before keep their text in the Activity log and the booking sheet, so this patch rewrites the old fixed texts to the
new ones. Only exact old texts change (and the one old text with a number in it); statuses, codes and every other
reason stay as they are."""

import frappe

OLD_TO_NEW = {
	"no mail for this action": "No email is sent for this change.",
	"booking no longer exists": "The booking no longer exists.",
	"the booking no longer exists": "The booking no longer exists.",
	"the request was answered or withdrawn": "The request was already answered or withdrawn.",
	"booking is not confirmed": "The booking is not confirmed.",
	"the meeting has already started": "The meeting has already started.",
	"host has no email address": "The host has no email address.",
	"invitee has no valid email address": "The invitee's email address is not valid.",
	"waiting for the email server": "Waiting for the email server.",
	"sent": "The email server took this email.",
	"Zoho not connected": "Zoho is not connected.",
	"host has no calendar connected": "The host has no calendar connected.",
	"host has no Google account connected": "The host has no Google account connected.",
	"host has no Zoho account connected": "The host has no Zoho account connected.",
	"host has no Google Meet account connected": "The host has no Google Meet account connected.",
	"host has no Zoho Meeting account connected": "The host has no Zoho Meeting account connected.",
	"host has no meeting account connected": "The host has no meeting account connected.",
	"the host is not on this booking": "The host is not on this booking.",
	"nothing was sent to Google for this booking": "Nothing was sent to Google for this booking.",
	"nothing was sent to Zoho for this booking": "Nothing was sent to Zoho for this booking.",
	"nothing was sent to Zoho Calendar for this booking": "Nothing was sent to Zoho Calendar for this booking.",
	"this event carries the Meet link of a group session that still has seats": "This event carries the Meet link of a group session that still has seats.",
	"already in Google Calendar": "Already in Google Calendar.",
	"already in Zoho": "Already in Zoho.",
	"already in Zoho Calendar": "Already in Zoho Calendar.",
	"a Google Meet link ends with its calendar event": "A Google Meet link ends with its calendar event.",
	"Meet link not ready after 60 s; it will be added later": "The Meet link was not ready after 60 s. It will be added later.",
	"no Google event to read": "There is no Google event to read.",
	"Google never produced a Meet link": "Google never made a Meet link.",
	"CRM setting: do nothing on cancel": "The CRM setting says to do nothing on cancel.",
	"no Zoho meeting was made for this booking": "No Zoho meeting was made for this booking.",
	"the group session still has seats": "The group session still has seats.",
	"the booking already has a video link": "The booking already has a video link.",
	"subscription no longer exists": "The subscription no longer exists.",
	"subscription is paused": "The subscription is paused.",
	"subscription is off": "The subscription is off.",
	"not a webhook event": "This change is not a webhook event.",
	"subscription deleted": "The subscription was deleted.",
}
OLD_LIMIT = "recipient limit: 10 booking mails to this address in 24 hours"
NEW_LIMIT = "Recipient limit reached: 10 booking emails to this address in 24 hours."


def execute():
	if not frappe.db.table_exists("Scheduler Job"):
		return
	J = frappe.qb.DocType("Scheduler Job")
	# BINARY: MariaDB compares case-insensitively, and a new sentence must not match an old text (Postgres is exact)
	exact = "binary reason=%s" if frappe.db.db_type == "mariadb" else "reason=%s"
	for old, new in {**OLD_TO_NEW, OLD_LIMIT: NEW_LIMIT}.items():
		frappe.db.sql(f"update `tabScheduler Job` set reason=%s where {exact}", (new, old))  # nosemgrep
	for prefix in ("nothing to send to Google for '", "nothing to send to Zoho for '", "nothing to send to Zoho Calendar for '"):
		rows = frappe.qb.from_(J).select(J.name, J.reason).where(J.reason.like(prefix + "%")).run(as_dict=True)
		for r in rows:
			if r.reason.startswith(prefix) and r.reason.endswith("'"):
				frappe.db.set_value("Scheduler Job", r.name, "reason", "N" + r.reason[1:] + ".", update_modified=False)
