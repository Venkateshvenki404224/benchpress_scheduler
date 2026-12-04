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
PY
echo "www/book.html written"
