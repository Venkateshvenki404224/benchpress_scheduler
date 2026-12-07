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
# Every script tag carries the per-request CSP nonce that www/scheduler.py and www/book.py set (SEC-07).
for path in (src, dst):
    page = open(path).read()
    page, n = re.subn(r"<script(?![^>]*\bnonce=)", '<script nonce="{{ csp_nonce }}"', page)
    if n < 3:
        sys.exit(f"expected at least 3 script tags in {path}, found {n}")
    open(path, "w").write(page)
PY
echo "www/book.html written"
