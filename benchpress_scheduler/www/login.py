"""/login in the app's own look (docs/login-override/README.md). Sign in, create an account, reset the password.

Frappe's page logic runs first and unchanged (frappe.www.login.get_context): a signed-in user is redirected, with
sanitize_redirect on redirect-to, and the context says whether sign-up, the password form, social logins, LDAP and
login with an email link are on. This controller only adds the auth shell's boot object (auth_pages.apply). The page
is www/login.html, written by `yarn build`; see auth_pages.py for why this app's page wins over Frappe's."""

from frappe.www import login as frappe_login

from benchpress_scheduler import auth_pages

no_cache = 1


def get_context(context):
	frappe_login.get_context(context)
	auth_pages.apply(context, "login", auth_pages.login_settings(context))
	return context
