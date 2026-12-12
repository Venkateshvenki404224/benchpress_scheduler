import frappe


def validate_relay(doc, method=None) -> None:
	"""Frappe checks the mail server only with a password or localhost, so a no-sign-in relay's wrong port went unseen."""
	if not (doc.enable_outgoing and doc.no_smtp_authentication):
		return
	if doc.auth_method == "OAuth" or doc.service == "Frappe Mail" or doc.awaiting_password:
		return
	flags = frappe.local.flags
	if frappe.in_test or flags.in_patch or flags.in_install or flags.in_migrate or flags.get("in_demo_load"):
		return
	if doc.password or doc.smtp_server in ("127.0.0.1", "localhost"):
		return  # Frappe has checked it
	doc.validate_smtp_conn()
