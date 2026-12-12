"""/welcome: what a signed-in person with no Scheduler role sees (a fresh sign-up). A calm page, not an error: the
account is ready, and a Scheduler admin in the workspace gives access (no admin is named).

desk_gate.home_page sends such an account here after sign-in. Signed out: to /login and back here. With a
Scheduler role (or System Manager): straight on to /scheduler, or to the /scheduler page in redirect-to."""

from urllib.parse import quote

import frappe

from benchpress_scheduler import auth_pages

no_cache = 1


def get_context(context):
	user = frappe.session.user
	if user == "Guest":
		auth_pages.redirect("/login?redirect-to=" + quote("/welcome", safe="/"))
	if auth_pages.has_scheduler_access(user):
		target = auth_pages.same_site_path(frappe.local.request.args.get("redirect-to"))
		if not (target == "/scheduler" or target.startswith(("/scheduler/", "/scheduler?"))):
			target = "/scheduler"
		auth_pages.redirect(target)
	full_name = frappe.utils.get_fullname(user)
	auth_pages.apply(context, "welcome", {"email": user, "full_name": full_name if full_name != user else ""})
	return context
