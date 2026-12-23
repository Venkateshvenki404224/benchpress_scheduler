"""SSRF guard for webhook URLs (ARCH 3.5, R-WHK-08). Provider hosts are constants and skip it.

``check_url`` resolves the host and refuses anything that is not a global address. Loopback and RFC 1918 are
allowed only on a test site that has developer mode on **and** the site config key
``scheduler_allow_local_webhooks`` (``local_allowed``), so the demo and the tests can post to a local receiver.
Developer mode alone is not enough: it is often set for the whole bench (SEC-13). Link-local (169.254.0.0/16,
fe80::/10, the cloud metadata addresses) never passes.

``safe_request`` then connects to the *checked* IP and keeps the original host name for the Host
header, SNI and certificate check (``PinnedAdapter``), so a DNS answer that changes between the
check and the connect cannot redirect the call.
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit, urlunsplit

import requests
from requests.adapters import HTTPAdapter

from benchpress_scheduler.compat import N_
from benchpress_scheduler.integrations.base import ProviderError, http_request

_RFC1918 = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fc00::/7")]
_ALWAYS_BLOCKED = [
	ipaddress.ip_network("169.254.0.0/16"),
	ipaddress.ip_network("fe80::/10"),
	ipaddress.ip_network("fd00:ec2::/32"),  # AWS IPv6 metadata
	ipaddress.ip_network("0.0.0.0/8"),
]


class BlockedURL(ProviderError):
	def __init__(self, message: str):
		super().__init__("blocked_url", False, message)


@dataclass(frozen=True)
class CheckedTarget:
	url: str
	scheme: str
	host: str
	port: int
	ip: str  # the address to connect to
	addresses: tuple[str, ...]


LOCAL_FLAG = "scheduler_allow_local_webhooks"


def local_allowed() -> bool:
	"""Loopback and private addresses: developer mode and this site's ``scheduler_allow_local_webhooks``, both."""
	try:
		import frappe

		return bool(frappe.conf.get("developer_mode")) and bool(frappe.conf.get(LOCAL_FLAG))
	except Exception:
		return False


def _unmap(ip):
	if ip.version == 6 and ip.ipv4_mapped is not None:
		return ip.ipv4_mapped
	return ip


def ip_allowed(ip_text: str, allow_local: bool) -> bool:
	try:
		ip = _unmap(ipaddress.ip_address(ip_text.split("%")[0]))
	except ValueError:
		return False
	if ip.is_link_local or any(ip in net for net in _ALWAYS_BLOCKED):
		return False
	if allow_local and (ip.is_loopback or any(ip in net for net in _RFC1918)):
		return True
	if ip.is_multicast or ip.is_reserved or ip.is_unspecified:
		return False
	return ip.is_global


def check_url(url: str, *, allow_local: bool | None = None, resolver=socket.getaddrinfo) -> CheckedTarget:
	"""Validate ``url`` and resolve it once. Raise ``BlockedURL`` if any address is not allowed."""
	dev = local_allowed() if allow_local is None else allow_local
	try:
		parts = urlsplit((url or "").strip())
		port = parts.port
	except ValueError:
		raise BlockedURL(N_("The URL is not valid.")) from None
	if parts.scheme not in ("http", "https"):
		raise BlockedURL(N_("Only http and https URLs are allowed."))
	host = parts.hostname
	if not host:
		raise BlockedURL(N_("The URL has no host."))
	if parts.username or parts.password:
		raise BlockedURL(N_("User names and passwords in the URL are not allowed."))
	port = port or (443 if parts.scheme == "https" else 80)

	addresses: list[str] = []
	try:
		ipaddress.ip_address(host)
		addresses.append(host)  # an IP literal needs no lookup
	except ValueError:
		try:
			infos = resolver(host, port, type=socket.SOCK_STREAM)
		except (socket.gaierror, UnicodeError, OSError):
			raise BlockedURL(N_("The host name could not be resolved.")) from None
		for info in infos:
			addr = info[4][0]
			if addr not in addresses:
				addresses.append(addr)
	if not addresses:
		raise BlockedURL(N_("The host name could not be resolved."))
	for addr in addresses:
		if not ip_allowed(addr, dev):
			raise BlockedURL(N_("This address is not allowed."))
	return CheckedTarget(url.strip(), parts.scheme, host, port, addresses[0], tuple(addresses))


class PinnedAdapter(HTTPAdapter):
	"""Connect to ``ip`` while the request keeps ``hostname`` for Host, SNI and certificate checks."""

	def __init__(self, hostname: str, ip: str, **kwargs):
		self._hostname = hostname
		self._ip = ip
		super().__init__(**kwargs)

	def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
		pool_kwargs["server_hostname"] = self._hostname
		pool_kwargs["assert_hostname"] = self._hostname
		super().init_poolmanager(connections, maxsize, block=block, **pool_kwargs)

	def send(self, request, **kwargs):
		parts = urlsplit(request.url)
		ip_host = f"[{self._ip}]" if ":" in self._ip else self._ip
		netloc = ip_host + (f":{parts.port}" if parts.port else "")
		default_port = 443 if parts.scheme == "https" else 80
		host_header = self._hostname if parts.port in (None, default_port) else f"{self._hostname}:{parts.port}"
		request.headers["Host"] = host_header
		request.url = urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
		return super().send(request, **kwargs)


def pinned_session(target: CheckedTarget) -> requests.Session:
	session = requests.Session()
	session.trust_env = False  # no proxy from the environment
	adapter = PinnedAdapter(target.host, target.ip)
	session.mount("http://", adapter)
	session.mount("https://", adapter)
	return session


def safe_request(
	method: str,
	url: str,
	*,
	allow_local: bool | None = None,
	resolver=socket.getaddrinfo,
	verify=True,
	**kwargs,
) -> requests.Response:
	"""``http_request`` for user-supplied URLs: checked, pinned, redirects never followed."""
	target = check_url(url, allow_local=allow_local, resolver=resolver)
	session = pinned_session(target)
	session.verify = verify
	kwargs.pop("allow_redirects", None)
	try:
		return http_request(method, target.url, session=session, allow_redirects=False, **kwargs)
	finally:
		session.close()
