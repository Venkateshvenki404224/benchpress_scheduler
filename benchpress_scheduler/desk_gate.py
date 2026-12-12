"""Desk gate (plan §9.3): only Administrator and System Manager reach Desk.

Everyone else who is signed in is sent to /scheduler with a 302 and `Cache-Control: no-store`.
Pattern of benchpress_care/desk_gate.py. The first path segment is matched whole (`desk`, `app`,
`apps`), after decoding and normalising, so `/./desk`, `/%20desk` or `/apps` all hit the gate and
`/appointments` does not. Three layers: `before_request`, the `DeskGatePage` renderer (refuses any
path whose www template is frappe/www/desk.html) and `refuse_desk_boot` (the Desk boot).

Guests pass: Desk sends them to /login itself.
"""

import os
import posixpath
from urllib.parse import unquote

import frappe
from werkzeug.exceptions import HTTPException
from werkzeug.utils import redirect

from benchpress_scheduler.api._common import ADMIN_ROLE, DESK_ROLES, HOST_ROLE

GATED_SEGMENTS = frozenset({"desk", "app", "apps"})
HOME = "/scheduler"
NO_STORE = "no-store, no-cache, must-revalidate, max-age=0"


def _first_segment(path: str) -> str:
	raw = unquote(path or "").replace("\\", "/")
	normalized = posixpath.normpath("/" + raw.strip("/ \t\r\n"))
	segment = normalized.lstrip("/").split("/", 1)[0].strip(" \t\r\n").lower()
	if segment.endswith(".html"):
		segment = segment[: -len(".html")]
	return segment


def _can_desk(user: str) -> bool:
	if user == "Administrator":
		return True
	return bool(set(frappe.get_roles(user)).intersection(DESK_ROLES))


def _session_user() -> str | None:
	session = getattr(frappe.local, "session", None)
	return getattr(session, "user", None) if session else None


def _signed_in_non_desk() -> bool:
	user = _session_user()
	return bool(user) and user != "Guest" and not _can_desk(user)


def _redirect():
	response = redirect(HOME, 302)
	response.headers["Cache-Control"] = NO_STORE
	return response


def before_request():
	request = getattr(frappe, "request", None)
	if request is None or request.method == "OPTIONS":
		return
	if _first_segment(request.path) not in GATED_SEGMENTS:
		return
	if not _signed_in_non_desk():
		return
	# A werkzeug HTTPException carrying the response (frappe.redirect() would render an error page).
	raise HTTPException(response=_redirect())


def _desk_template_paths() -> set[str]:
	www = os.path.join(frappe.get_app_path("frappe"), "www")
	return {os.path.realpath(os.path.join(www, name)) for name in ("desk.html", "desk.py")}


class DeskGatePage:
	"""page_renderer hook: a non-desk user never gets the Desk www page, whatever the spelling."""

	def __init__(self, path, http_status_code=None):
		self.path = path or ""
		self.http_status_code = http_status_code

	def can_render(self) -> bool:
		if "desk" not in unquote(self.path).lower() or not _signed_in_non_desk():
			return False
		from frappe.website.page_renderers.template_page import TemplatePage

		page = TemplatePage(self.path, self.http_status_code)
		template_path = getattr(page, "template_path", None)
		app_path = getattr(page, "app_path", None)
		if not template_path or not app_path:
			return False
		return os.path.realpath(os.path.join(app_path, template_path)) in _desk_template_paths()

	def render(self):
		from frappe.website.utils import build_response

		return build_response(self.path, "", 302, {"Location": HOME, "Cache-Control": NO_STORE})


def refuse_desk_boot(bootinfo=None):
	"""extend_bootinfo hook: the Desk boot is refused to users without Desk access."""
	user = frappe.session.user
	if _can_desk(user):
		return
	frappe.throw(frappe._("Desk is not available for your role."), frappe.PermissionError)


def home_page(user: str | None = None):
	"""get_website_user_home_page hook: hosts and admins land on the host app."""
	user = user or frappe.session.user
	if not user or user == "Guest":
		return None
	roles = set(frappe.get_roles(user))
	if user == "Administrator" or roles.intersection({HOST_ROLE, ADMIN_ROLE, *DESK_ROLES}):
		return "scheduler"
	# A fresh account with no Scheduler role (a sign-up) lands on the calm /welcome page, not an error (auth_pages.py).
	from benchpress_scheduler.auth_pages import no_role_home_page

	return no_role_home_page(user, roles)
