"""Webhook signing (plan 3.7).

Header value: ``t=<unix>,v1=<hex(HMAC-SHA256(secret, "<t>." + body))>``.
Receivers reject a ``t`` older than 180 seconds.
"""

import hashlib
import hmac
import time

TOLERANCE_SECONDS = 180


def _to_bytes(value) -> bytes:
	if isinstance(value, bytes):
		return value
	return str(value).encode("utf-8")


def _digest(secret, body, t: int) -> str:
	message = str(int(t)).encode("ascii") + b"." + _to_bytes(body)
	return hmac.new(_to_bytes(secret), message, hashlib.sha256).hexdigest()


def sign(secret, body, t: int | None = None) -> str:
	"""Return ``t=<unix>,v1=<hex>`` for ``body`` (the exact bytes that are sent)."""
	t = int(time.time()) if t is None else int(t)
	return f"t={t},v1={_digest(secret, body, t)}"


def parse_header(header: str) -> tuple[int | None, list[str]]:
	"""Return ``(t, [v1 signatures])``; ``t`` is None when missing or malformed."""
	t = None
	signatures: list[str] = []
	for part in (header or "").split(","):
		key, sep, value = part.strip().partition("=")
		if not sep:
			continue
		if key == "t":
			try:
				t = int(value)
			except ValueError:
				return None, []
		elif key == "v1":
			signatures.append(value)
	return t, signatures


def verify(secret, body, header: str, tolerance: int = TOLERANCE_SECONDS, now: float | None = None) -> bool:
	"""True when the header carries a valid v1 signature and ``t`` is within ``tolerance`` seconds.

	A timestamp older than ``tolerance`` (or that far in the future) is rejected. Several v1
	values are accepted so a rotated secret can overlap.
	"""
	t, signatures = parse_header(header)
	if t is None or not signatures:
		return False
	now = time.time() if now is None else now
	if abs(now - t) > tolerance:
		return False
	expected = _digest(secret, body, t)
	ok = False
	for candidate in signatures:
		# compare every candidate: no early exit that leaks which one matched
		ok |= hmac.compare_digest(candidate.lower(), expected)
	return ok
