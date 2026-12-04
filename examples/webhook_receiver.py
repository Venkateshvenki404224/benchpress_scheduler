#!/usr/bin/env python3
"""Benchpress Scheduler example webhook receiver (standard library only).

Listens on 127.0.0.1:8099 and checks the Benchpress-Signature header:

    Benchpress-Signature: t=<unix>,v1=<hex(HMAC-SHA256(secret, "<t>." + body))>

A request whose t is more than 180 seconds old (or too far in the future) is rejected.
Prints one line per request:  "signature OK <type> <booking uid>"  or  "signature BAD".

The secret is read on every request from, in order: the WEBHOOK_SECRET environment
variable, then the file in WEBHOOK_SECRET_FILE (default /tmp/sched-demo-webhook.secret).
It is never printed.

Run:  python3 webhook_receiver.py [--port 8099] [--host 127.0.0.1]
"""
import argparse
import hashlib
import hmac
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

TOLERANCE_SECONDS = 180
MAX_BODY = 1024 * 1024
SECRET_FILE = os.environ.get("WEBHOOK_SECRET_FILE", "/tmp/sched-demo-webhook.secret")


def load_secret():
    secret = os.environ.get("WEBHOOK_SECRET")
    if secret:
        return secret.strip()
    try:
        with open(SECRET_FILE, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def verify(header, body, secret, now=None):
    """Return True only for a valid, fresh signature."""
    if not header or not secret:
        return False
    parts = {}
    for item in header.split(","):
        key, sep, value = item.strip().partition("=")
        if sep:
            parts.setdefault(key, []).append(value)
    try:
        t = int(parts["t"][0])
    except (KeyError, ValueError, IndexError):
        return False
    now = time.time() if now is None else now
    if abs(now - t) > TOLERANCE_SECONDS:
        return False
    expected = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest().encode()
    # compare bytes: a non-ASCII header value must fail the check, not raise
    return any(hmac.compare_digest(expected, v.encode()) for v in parts.get("v1", []))


class Handler(BaseHTTPRequestHandler):
    server_version = "BenchpressDemoReceiver"

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY:
            self._reply(413, b"too large")
            print("signature BAD", flush=True)
            return
        body = self.rfile.read(length)
        ok = verify(self.headers.get("Benchpress-Signature", ""), body, load_secret())
        if ok:
            try:
                payload = json.loads(body)
                etype = str(payload.get("type", "?"))
                uid = str((payload.get("data") or {}).get("booking_uid", "-"))
            except (ValueError, AttributeError):
                etype, uid = "?", "-"
            print(f"signature OK {etype} {uid}", flush=True)
            self._reply(200, b"ok")
        else:
            print("signature BAD", flush=True)
            self._reply(401, b"bad signature")

    def do_GET(self):
        self._reply(200, b"benchpress webhook receiver")

    def _reply(self, code, data):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):  # keep the log to our own lines
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8099)
    args = ap.parse_args()
    srv = HTTPServer((args.host, args.port), Handler)
    print(f"listening on {args.host}:{args.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        sys.exit(0)


if __name__ == "__main__":
    main()
