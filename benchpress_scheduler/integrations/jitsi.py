"""Jitsi: the credential-free video link (plan §3.6, §3.8).

A Jitsi room needs no account and no API call: the room name is the secret. ``new_room_url`` only
builds a string, so the booking engine can call it inside the booking transaction.
"""

from __future__ import annotations

import re
import secrets

DEFAULT_BASE = "https://meet.jit.si"
ROOM_PREFIX = "benchpress"
_BASE_RE = re.compile(r"^https://[A-Za-z0-9.-]+(:\d{1,5})?(/[A-Za-z0-9._~/-]*)?$")


def base_url() -> str:
	"""The Jitsi server from Scheduler Settings; the public default if unset or not a clean https URL."""
	try:
		import frappe

		value = (frappe.get_cached_doc("Scheduler Settings").get("jitsi_base_url") or "").strip()
	except Exception:
		value = ""
	value = value.rstrip("/")
	return value if value and _BASE_RE.match(value) else DEFAULT_BASE


def new_room_url(base: str | None = None) -> str:
	"""``<base>/<prefix>-<22 URL-safe characters>``. 16 random bytes; no HTTP call."""
	root = (base or base_url()).rstrip("/")
	return f"{root}/{ROOM_PREFIX}-{secrets.token_urlsafe(16)}"


class Jitsi:
	"""MeetingAdapter for the credential-free option."""

	def create_meeting(self, conn=None, booking=None) -> dict:
		return {"url": new_room_url(), "meeting_id": ""}

	def delete_meeting(self, conn=None, meeting_id: str = "") -> None:
		return None
