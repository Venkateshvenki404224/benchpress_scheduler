"""Packaging: apps-screen tile, installable manifest on /scheduler only, demo identity files."""

import json
import os
import re
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from benchpress_scheduler.demo import data as D

PKG = os.path.dirname(os.path.dirname(__file__))
PUBLIC = os.path.join(PKG, "public")


def _asset(url: str) -> str:
	return os.path.join(PUBLIC, url.replace("/assets/benchpress_scheduler/", "", 1))


class TestPackaging(IntegrationTestCase):
	def test_apps_screen_hook(self):
		(tile,) = frappe.get_hooks("add_to_apps_screen", app_name="benchpress_scheduler")
		self.assertEqual((tile["name"], tile["title"], tile["route"]), ("benchpress_scheduler", "Scheduler", "/scheduler"))
		self.assertTrue(os.path.isfile(_asset(tile["logo"])))
		self.assertEqual(tile["has_permission"], "benchpress_scheduler.permissions.has_app_permission")

	def test_required_frappe_version_matches_pyproject(self):
		import tomllib

		from benchpress_scheduler import hooks

		root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
		with open(os.path.join(root, "pyproject.toml"), "rb") as fh:
			declared = tomllib.load(fh)["tool"]["bench"]["frappe-dependencies"]["frappe"]
		self.assertEqual(hooks.required_frappe_version, declared)

	def test_has_app_permission_roles(self):
		from benchpress_scheduler.permissions import has_app_permission

		for roles, expected in (
			(["Scheduler Host"], True),
			(["Scheduler Admin"], True),
			(["System Manager"], True),
			(["Guest"], False),
			(["Customer", "Employee"], False),
		):
			with patch("frappe.get_roles", return_value=roles):
				self.assertIs(has_app_permission(), expected, roles)

	def test_manifest_and_icons(self):
		with open(os.path.join(PUBLIC, "manifest.json")) as f:
			m = json.load(f)
		self.assertEqual((m["short_name"], m["start_url"], m["scope"], m["display"]), ("Scheduler", "/scheduler/", "/scheduler/", "standalone"))
		purposes = {(i["sizes"], i["purpose"]) for i in m["icons"]}
		self.assertEqual(purposes, {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")})
		for icon in m["icons"]:
			self.assertTrue(os.path.isfile(_asset(icon["src"])), icon["src"])

	def test_only_the_host_shell_is_installable(self):
		www = os.path.join(PKG, "www")
		host = open(os.path.join(www, "scheduler.html")).read()
		guest = open(os.path.join(www, "book.html")).read()
		self.assertIn('rel="manifest"', host)
		self.assertIn("apple-touch-icon", host)
		for needle in ("manifest", "apple-touch-icon", "theme-color"):
			self.assertNotRegex(guest, re.compile(r'(rel|name)="[^"]*' + needle))

	def test_demo_identity_files_exist(self):
		for url in (D.LOGO, D.LOGO_DARK, D.FAVICON, *D.AVATARS.values()):
			self.assertTrue(os.path.isfile(_asset(url)), url)
		self.assertEqual(set(D.AVATARS), set(D.USERS))
