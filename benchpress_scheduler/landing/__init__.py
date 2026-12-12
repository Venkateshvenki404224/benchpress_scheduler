"""The Benchpress Scheduler product page at the site address, for signed-out visitors, when a System Manager turns it
on (Settings > System, "Show the product page at the site address"). Off by default: "/" behaves as Frappe has it.

The switch is Website Settings `home_page`: on sets it to `product`, off clears it when it is ours (an address
someone else set stays). Frappe's own home page resolution then does the rest (frappe/website/utils.py
get_home_page): a signed-out visitor at "/" gets the `product` page, a signed-in host keeps /scheduler
(desk_gate.home_page wins over the global home page) and a fresh account keeps /welcome.

The page itself is the static file next to this module (index.html, the design in landing/ of the project, with its
assets under public/landing). `ProductPage` is a page_renderer hook that serves it for the `product` route while the
switch is on (404 otherwise), with the per-request CSP nonce put on its two inline scripts. It never goes through
Jinja, so the page's own CSS and JavaScript stay byte for byte as designed. sync.py rebuilds index.html from the
design folder.
"""

from __future__ import annotations

import os

import frappe

ROUTE = "product"
NONCE_MARK = "__CSP_NONCE__"
PAGE = os.path.join(os.path.dirname(__file__), "index.html")


def is_on() -> bool:
	if frappe.flags.get("sched_product_page_on"):
		return True
	try:
		value = frappe.db.get_single_value("Website Settings", "home_page") or ""
	except Exception:
		frappe.clear_last_message()
		return False
	return value.strip("/ ") == ROUTE


def _clear_caches():
	"""What a Website Settings save clears (website_settings.py clear_cache): the page cache and every cached home page."""
	frappe.get_doc("Website Settings").clear_cache()


def set_on(on: bool) -> None:
	current = (frappe.db.get_single_value("Website Settings", "home_page") or "").strip("/ ")
	if on and current != ROUTE:
		value = ROUTE
	elif not on and current == ROUTE:
		value = ""
	else:
		return
	# set_single_value: Website Settings.validate would check the route through the path resolver, which asks
	# is_on() and reads the value this call is about to save.
	frappe.db.set_single_value("Website Settings", "home_page", value)
	_clear_caches()


def page_html() -> str:
	with open(PAGE, encoding="utf-8") as f:
		return f.read()


class ProductPage:
	"""page_renderer hook: the product page for the `product` route (and so for "/" when it is the home page)."""

	def __init__(self, path, http_status_code=None):
		self.path = (path or "").strip("/ ")
		self.http_status_code = http_status_code

	def can_render(self) -> bool:
		return self.path == ROUTE and os.path.isfile(PAGE) and is_on()

	def render(self):
		from frappe.website.utils import build_response

		from benchpress_scheduler.security.headers import page_nonce

		html = page_html().replace(NONCE_MARK, page_nonce())
		return build_response(self.path, html, 200, {"Cache-Control": "no-cache"})
