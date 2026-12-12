#!/usr/bin/env bash
# Run after `yarn build` (inside the container, under /tmp/sched-yarn.lock).
# Vite writes www/scheduler.html (host shell). The guest shell www/book.html is a byte copy: same assets, same boot
# loop; the router choice comes from window.sched_boot.kind set by www/book.py.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
www="$here/../../benchpress_scheduler/www"
[ -f "$www/scheduler.html" ] || { echo "www/scheduler.html missing: run yarn build first" >&2; exit 1; }
# Same shell minus the PWA block (manifest, apple-touch-icon, theme-color): /book is not an installable app.
python3 - "$www/scheduler.html" "$www/book.html" <<'PY'
import re, sys
src, dst = sys.argv[1:3]
html = open(src).read()
out, n = re.subn(r"[ \t]*<!--sched:pwa-->.*?<!--/sched:pwa-->\n?", "", html, flags=re.S)
if n != 1:
    sys.exit("PWA block not found exactly once in www/scheduler.html")
open(dst, "w").write(out)
# The sign-in pages (login-agent; kind 'auth' from www/login.py, update_password.py and welcome.py) use the same
# shell; app/benchpress_scheduler/auth_pages.py says why these files win over Frappe's own pages.
import os
auth = [os.path.join(os.path.dirname(dst), n) for n in ("login.html", "update-password.html", "welcome.html")]
for path in auth:
    open(path, "w").write(out)
# Every script tag carries the per-request CSP nonce that www/scheduler.py, www/book.py and auth_pages.py set (SEC-07).
for path in (src, dst, *auth):
    page = open(path).read()
    page, n = re.subn(r"<script(?![^>]*\bnonce=)", '<script nonce="{{ csp_nonce }}"', page)
    if n < 3:
        sys.exit(f"expected at least 3 script tags in {path}, found {n}")
    open(path, "w").write(page)
PY
# T56-16 (gate 28): on a booking page, fetch the booking page's code together with the entry instead of one step at a
# time (entry, then router.guest, then BookingPage and its parts). The file list is the static closure the bundle
# report measured (.reports/bundle.json, guest_booking, written by `vite build`), minus the entry itself. The links sit
# inside a Jinja condition on the page path (form_dict app_path, from the /book/<path:app_path> route rule in hooks.py),
# so /book/, a host's page and the manage page do not fetch the calendar code.
# https://html.spec.whatwg.org/multipage/links.html#link-type-modulepreload
python3 - "$www/book.html" "$here/../.reports/bundle.json" <<'PY'
import json, re, sys
page_path, report_path = sys.argv[1:3]
closure = json.load(open(report_path))["closures"]["guest_booking"]["js_files"]
files = sorted(f for f in closure if not re.fullmatch(r"assets/index-[\w-]+\.js", f))
if not any(f.startswith("assets/BookingPage-") for f in files) or not any(f.startswith("assets/router.guest-") for f in files):
    sys.exit("bundle report: the guest_booking closure has no BookingPage or router.guest chunk")
links = "\n".join(f'    <link rel="modulepreload" crossorigin href="/assets/benchpress_scheduler/frontend/{f}" />' for f in files)
block = (
    "    <!--sched:preload-booking: only on a booking page, /book/[e/](h|t|team)/<a>/<b> or /book/[e/]<host>/<type> -->\n"
    "    {%- set _bp = (frappe.form_dict.get('app_path') or '').strip('/').split('/') %}{% if _bp and _bp[0] == 'e' %}{% set _bp = _bp[1:] %}{% endif %}\n"
    "    {%- if (_bp|length == 3 and _bp[0] in ('h', 't', 'team')) or (_bp|length == 2 and _bp[0] not in ('h', 't', 'team', 'r')) %}\n"
    f"{links}\n"
    "    {%- endif %}\n"
)
html = open(page_path).read()
html, n = re.subn(r'\n(?=[ \t]*<script nonce="\{\{ csp_nonce \}\}" type="module")', lambda m: "\n" + block, html, count=1)
if n != 1:
    sys.exit("the entry module script was not found in www/book.html")
open(page_path, "w").write(html)
PY
echo "www/book.html, login.html, update-password.html and welcome.html written"
