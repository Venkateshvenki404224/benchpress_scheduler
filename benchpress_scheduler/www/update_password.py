"""/update-password in the app's own look: the set-password page of the invite and reset emails
(/update-password?key=...) and the change-password page of a signed-in user.

Frappe's page logic runs first (frappe.www.update_password.get_context). The page posts to Frappe's own
frappe.core.doctype.user.user.update_password and test_password_strength. The page is www/update-password.html,
written by `yarn build`."""

import frappe
from frappe.www import update_password as frappe_update_password

from benchpress_scheduler import auth_pages

no_cache = 1


def get_context(context):
	frappe_update_password.get_context(context)
	user = frappe.session.user
	auth_pages.apply(
		context,
		"update-password",
		{
			"signed_in": user != "Guest",
			"email": user if user not in ("Guest", "Administrator") else "",
			"password_policy": bool(frappe.utils.cint(frappe.get_system_settings("enable_password_policy"))),
		},
	)
	return context
