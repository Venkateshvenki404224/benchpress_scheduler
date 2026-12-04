"""Zoho data centres (docs/research/03-integrations.md section 6.1).

Each Zoho account lives in one data centre. The token response carries ``api_domain`` and
``location``; adapters read those instead of hardcoding, and ``validate_api_domain`` makes
sure a token response cannot point the adapter at a non-Zoho host.

``calendar_base`` and ``meeting_base`` for data centres other than ``com`` follow Zoho's
host naming pattern but were not confirmed by the research: ``verified`` is False for them
and the UI/docs must not claim they work until tested with real credentials.
"""

from urllib.parse import urlparse

# code -> (label, accounts host, CRM api host, Zoho top-level domain, verified)
_DCS = {
	"com": ("United States (.com)", "accounts.zoho.com", "www.zohoapis.com", "zoho.com", True),
	"eu": ("Europe (.eu)", "accounts.zoho.eu", "www.zohoapis.eu", "zoho.eu", True),
	"in": ("India (.in)", "accounts.zoho.in", "www.zohoapis.in", "zoho.in", True),
	"com.au": ("Australia (.com.au)", "accounts.zoho.com.au", "www.zohoapis.com.au", "zoho.com.au", False),
	"jp": ("Japan (.jp)", "accounts.zoho.jp", "www.zohoapis.jp", "zoho.jp", False),
	"ca": ("Canada (.ca)", "accounts.zohocloud.ca", "www.zohoapis.ca", "zohocloud.ca", False),
	"sa": ("Saudi Arabia (.sa)", "accounts.zoho.sa", "www.zohoapis.sa", "zoho.sa", False),
	"uk": ("United Kingdom (.uk)", "accounts.zoho.uk", "www.zohoapis.uk", "zoho.uk", False),
}

DEFAULT_DC = "com"

# Hosts a token response's api_domain may use: zohoapis.<tld> or zoho.<tld> style names.
_ALLOWED_SUFFIXES = tuple(
	sorted({f"zohoapis.{c}" for c in _DCS} | {v[3] for v in _DCS.values()} | {"zohocloud.ca"})
)


class UnknownDataCentre(ValueError):
	pass


def data_centres() -> list[dict]:
	"""For the settings dropdown: [{code, label, verified}]."""
	return [{"code": c, "label": v[0], "verified": v[4]} for c, v in _DCS.items()]


def normalize(dc: str | None) -> str:
	"""Accept ``com``, ``.com``, ``COM``, ``zoho.in``; return the canonical code."""
	code = (dc or DEFAULT_DC).strip().lower().lstrip(".")
	if code.startswith("zoho."):
		code = code[len("zoho.") :]
	if code not in _DCS:
		raise UnknownDataCentre(f"Unknown Zoho data centre: {dc!r}")
	return code


def accounts_url(dc: str | None) -> str:
	return "https://" + _DCS[normalize(dc)][1]


def auth_url(dc: str | None) -> str:
	return accounts_url(dc) + "/oauth/v2/auth"


def token_url(dc: str | None) -> str:
	return accounts_url(dc) + "/oauth/v2/token"


def revoke_url(dc: str | None) -> str:
	return accounts_url(dc) + "/oauth/v2/token/revoke"


def crm_base(dc: str | None) -> str:
	return "https://" + _DCS[normalize(dc)][2]


def calendar_base(dc: str | None) -> str:
	return "https://calendar." + _DCS[normalize(dc)][3] + "/api/v1"


def meeting_base(dc: str | None) -> str:
	return "https://meeting." + _DCS[normalize(dc)][3] + "/api/v2"


def is_verified(dc: str | None) -> bool:
	return _DCS[normalize(dc)][4]


def from_location(location: str | None) -> str | None:
	"""Map the ``location`` value of a token response (``us``, ``eu``, ``in``...) to a code, or None."""
	loc = (location or "").strip().lower()
	if loc == "us":
		return "com"
	if loc == "au":
		return "com.au"
	return loc if loc in _DCS else None


def validate_api_domain(api_domain: str | None) -> str | None:
	"""Return ``api_domain`` (no trailing slash) when it is an https Zoho host, else None."""
	try:
		parsed = urlparse((api_domain or "").strip())
	except ValueError:
		return None
	host = (parsed.hostname or "").lower()
	if parsed.scheme != "https" or not host or parsed.username or parsed.password:
		return None
	if parsed.port not in (None, 443) or parsed.path not in ("", "/"):
		return None
	if any(host == s or host.endswith("." + s) for s in _ALLOWED_SUFFIXES):
		return f"https://{host}"
	return None
