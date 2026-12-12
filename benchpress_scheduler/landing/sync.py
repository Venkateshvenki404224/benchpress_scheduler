"""Rebuild the served product page from the design folder (the project's landing/index.html and landing/assets).

    python3 app/benchpress_scheduler/landing/sync.py <path to landing/>

The design stays the source; this writes landing/index.html of this package and copies its assets to
public/landing (served at /assets/benchpress_scheduler/landing/). The page is changed only where serving it from a
workspace needs it, so its look and behaviour stay as designed:

  * asset paths become absolute: the fonts and the logo are the app's own identical files (/assets/benchpress_scheduler/
    fonts, images/benchpress-scheduler.svg); everything else comes from /assets/benchpress_scheduler/landing/;
  * each inline <script> gets nonce="__CSP_NONCE__", which ProductPage replaces with the per-request nonce of the
    script policy (security/headers.py); three.js loads from this site, which script-src 'self' allows;
  * the "Book a demo" links go to a real booking page on this site (the demo data's intro call), relative;
  * the navigation gains "Sign in" (/login), so a visitor at the site address can still reach the sign-in page.
    The design has no sign-up call to action; if one is added, point it at /login#signup.
GitHub links stay. No Jinja, no build step.
"""

from __future__ import annotations

import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.join(os.path.dirname(HERE), "public", "landing")
ASSETS = "/assets/benchpress_scheduler/landing/"
DEMO_FROM = "https://scheduler.benchpress.example.com/book/h/benchpress/demo"
DEMO_TO = "/book/h/demo-host1/intro-call"  # demo/data.py EVENT_TYPES["intro"]: Tom Becker's Intro call (30 min)
SIGN_IN = '<li><a href="#pricing">Pricing</a></li>'
NONCE = "__CSP_NONCE__"
COPY = ("benchpress.webp", "avatars", "shots", "vendor")


def transform(html: str) -> str:
	html = html.replace('"assets/fonts/IBMPlexSans-', '"/assets/benchpress_scheduler/fonts/IBMPlexSans-')
	html = html.replace('"assets/logo.svg"', '"/assets/benchpress_scheduler/images/benchpress-scheduler.svg"')
	html = re.sub(r"""(?<=["'(])assets/""", ASSETS, html)
	html, n = re.subn(r"<script>", f'<script nonce="{NONCE}">', html)
	if n != 2 or re.search(r"<script(?![^>]*\bnonce=)", html):
		sys.exit(f"expected two inline scripts, each to carry the nonce (found {n})")
	if re.search(r"\son[a-z]+=", html):
		sys.exit("an inline event handler: a nonce cannot cover it")
	html = html.replace(DEMO_FROM, DEMO_TO)
	if "benchpress.example.com" in html:
		sys.exit("a link to the placeholder domain is left")
	if html.count(SIGN_IN) != 1:
		sys.exit("the navigation's last link moved: add Sign in by hand")
	html = html.replace(SIGN_IN, SIGN_IN + '\n        <li><a href="/login">Sign in</a></li>')
	return html


def main(src: str) -> None:
	with open(os.path.join(src, "index.html"), encoding="utf-8") as f:
		html = transform(f.read())
	with open(os.path.join(HERE, "index.html"), "w", encoding="utf-8") as f:
		f.write(html)
	os.makedirs(PUBLIC, exist_ok=True)
	for name in COPY:
		a, b = os.path.join(src, "assets", name), os.path.join(PUBLIC, name)
		if os.path.isdir(a):
			shutil.copytree(a, b, dirs_exist_ok=True)
		else:
			shutil.copy2(a, b)
	print(f"wrote {os.path.join(HERE, 'index.html')} and {PUBLIC}")


if __name__ == "__main__":
	if len(sys.argv) != 2:
		sys.exit(__doc__)
	main(sys.argv[1])
