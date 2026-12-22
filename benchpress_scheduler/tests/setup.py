"""hooks.py `before_tests`: what every test run starts from."""

import frappe

from benchpress_scheduler.landing.demo_link import SETTINGS


def before_tests():
	"""The hosts tests make must not gain the product page's default event type; test_landing_demo_link.py resets this."""
	frappe.db.set_single_value(SETTINGS, "demo_link_created", 1)
	frappe.db.commit()  # nosemgrep: the test runner rolls back each test class
