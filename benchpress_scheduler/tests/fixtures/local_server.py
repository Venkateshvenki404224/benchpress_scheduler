"""A tiny loopback HTTP/HTTPS server for tests. It records the Host header and the TLS SNI name.

Loopback only: no test that uses it needs network access. The certificate is generated at run
time for a fake host name (``hooks.example.com``) and is never written outside a temp dir.
"""

import datetime
import http.server
import ipaddress
import ssl
import tempfile
import threading
from pathlib import Path


def make_cert(hostname: str, directory: str) -> tuple[str, str]:
	from cryptography import x509
	from cryptography.hazmat.primitives import hashes, serialization
	from cryptography.hazmat.primitives.asymmetric import rsa
	from cryptography.x509.oid import NameOID

	key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
	name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, hostname)])
	now = datetime.datetime.now(datetime.timezone.utc)
	cert = (
		x509.CertificateBuilder()
		.subject_name(name)
		.issuer_name(name)
		.public_key(key.public_key())
		.serial_number(x509.random_serial_number())
		.not_valid_before(now - datetime.timedelta(minutes=5))
		.not_valid_after(now + datetime.timedelta(days=1))
		.add_extension(x509.SubjectAlternativeName([x509.DNSName(hostname)]), critical=False)
		.sign(key, hashes.SHA256())
	)
	cert_path = str(Path(directory) / "cert.pem")
	key_path = str(Path(directory) / "key.pem")
	Path(cert_path).write_bytes(cert.public_bytes(serialization.Encoding.PEM))
	Path(key_path).write_bytes(
		key.private_bytes(
			serialization.Encoding.PEM,
			serialization.PrivateFormat.TraditionalOpenSSL,
			serialization.NoEncryption(),
		)
	)
	return cert_path, key_path


class LocalServer:
	"""``with LocalServer() as s:`` then ``s.port``, ``s.seen`` (list of dicts), ``s.cert_path``."""

	def __init__(self, tls_hostname: str | None = None, responses=None):
		self.tls_hostname = tls_hostname
		self.seen: list[dict] = []
		self.sni: list[str | None] = []
		self.cert_path = None
		self._tmp = None
		self._responses = responses or []

	def __enter__(self):
		outer = self

		class Handler(http.server.BaseHTTPRequestHandler):
			def log_message(self, *a):
				pass

			def _handle(self):
				length = int(self.headers.get("Content-Length") or 0)
				body = self.rfile.read(length) if length else b""
				outer.seen.append({"path": self.path, "host": self.headers.get("Host"), "body": body, "headers": dict(self.headers)})
				status, headers = 200, {}
				if outer._responses:
					status, headers = outer._responses.pop(0)
				self.send_response(status)
				for k, v in headers.items():
					self.send_header(k, v)
				self.send_header("Content-Length", "2")
				self.end_headers()
				self.wfile.write(b"ok")

			do_GET = do_POST = do_PUT = do_DELETE = _handle

		class Server(http.server.ThreadingHTTPServer):
			def handle_error(self, request, client_address):
				pass  # a client that rejects our certificate resets the connection: expected

		self.httpd = Server(("127.0.0.1", 0), Handler)
		if self.tls_hostname:
			self._tmp = tempfile.TemporaryDirectory()
			self.cert_path, key_path = make_cert(self.tls_hostname, self._tmp.name)
			ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
			ctx.load_cert_chain(self.cert_path, key_path)
			ctx.sni_callback = lambda sock, name, c: self.sni.append(name)
			self.httpd.socket = ctx.wrap_socket(self.httpd.socket, server_side=True)
		self.port = self.httpd.server_address[1]
		self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
		self.thread.start()
		return self

	def __exit__(self, *exc):
		self.httpd.shutdown()
		self.httpd.server_close()
		if self._tmp:
			self._tmp.cleanup()
