"""Counters for limits the `rate_limit` decorator cannot express (plan §3.2).

The decorator puts the raw value of its `key` request field into the Redis key name. For a manage
token that would write raw tokens into cache key names, so the token methods and the per-email cap
use these helpers instead, keyed on a short SHA-256 prefix. Nothing here ever stores a raw value."""

import hashlib

import frappe

DEFAULT_SECONDS = 3600
TOKEN_LENGTH = 43
_URLSAFE = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")


def multiplier() -> float:
	"""Site-config key `scheduler_rl_multiplier` (default 1). Never set by an API."""
	try:
		value = float(frappe.conf.get("scheduler_rl_multiplier") or 1)
	except (TypeError, ValueError):
		value = 1.0
	return value if value > 0 else 1.0


def scaled(limit: int):
	"""A callable limit for `rate_limit(limit=...)`, scaled by the site multiplier."""
	return lambda: max(1, int(limit * multiplier()))


def hash_prefix(value: str) -> str:
	"""First 16 hex characters of the SHA-256 of `value`."""
	return hashlib.sha256(value.encode("utf-8", "replace")).hexdigest()[:16]


def looks_like_token(value: object) -> bool:
	"""True for exactly 43 URL-safe characters. Anything else is a not-found with no database call."""
	return isinstance(value, str) and len(value) == TOKEN_LENGTH and _URLSAFE.issuperset(value)


def hit(scope: str, subject_token: str, limit: int, seconds: int = DEFAULT_SECONDS, cost: int = 1) -> int:
	"""Count `cost` against `scope:hash(subject_token)`; raise RATE_LIMITED past `limit`.

	`subject_token` is a manage token or an email. It is named so (plan §8.1-13) because Frappe's traceback
	sanitizer hides only variables whose names contain token or secret.

	Returns the new count."""
	from benchpress_scheduler.api._common import sched_error

	cache_key = frappe.cache.make_key(f"sched_rl:{scope}:{hash_prefix(subject_token)}:{seconds}")
	frappe.cache.set(cache_key, 0, ex=seconds, nx=True)  # nosemgrep: frappe-cache-breaks-multitenancy
	count = frappe.cache.incrby(cache_key, cost)
	if count > max(1, int(limit * multiplier())):
		sched_error("RATE_LIMITED", frappe._("Too many requests. Please try again later."))
	return count


def hit_token(scope: str, token_value: str, limit: int, seconds: int = DEFAULT_SECONDS) -> int:
	"""The token counter: keyed on the hash prefix; a value that is not shaped like a token counts double."""
	cost = 1 if looks_like_token(token_value) else 2
	return hit(scope, str(token_value)[:256], limit, seconds, cost)


def hit_unknown_token(scope: str, token_value: str, limit: int, seconds: int = DEFAULT_SECONDS) -> int:
	"""Called when a well-shaped token was not found: one more count, so unknown tokens count double."""
	return hit(scope, str(token_value)[:256], limit, seconds, 1)
