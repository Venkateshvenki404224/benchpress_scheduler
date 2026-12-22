"""Rebuild the served product page from the design folder (the project's landing/index.html and landing/assets).

    python3 app/benchpress_scheduler/landing/sync.py <path to landing/>

The design stays the source; this writes landing/index.html of this package and copies its assets to
public/landing (served at /assets/benchpress_scheduler/landing/). The page is changed only where serving it from a
workspace needs it, so its look and behaviour stay as designed:

  * asset paths become absolute: the fonts and the logo are the app's own identical files (/assets/benchpress_scheduler/
    fonts, images/benchpress-scheduler.svg); everything else comes from /assets/benchpress_scheduler/landing/;
  * each inline <script> gets nonce="__CSP_NONCE__", which ProductPage replaces with the per-request nonce of the
    script policy (security/headers.py); three.js loads from this site, which script-src 'self' allows;
  * the "Book a demo" links go to the Benchpress product demo booking page (absolute, so the link works from any
    install); with embed.js they open it as a popup over the page instead of leaving it (the plain link stays for a
    browser without JavaScript), and a floating "Book a demo" button opens the same popup (docs/EMBED.md);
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
DEMO_TO = "https://scheduler.benchpress.cloud/book/h/venkatesh-m/product-demo"  # the product demo, booked with us
DEMO_EMBED = DEMO_TO.replace("/book/h/", "/book/e/h/", 1)  # the framable route of the same event type
ACCENT = "#067764"  # --color-accent of the page as hex: data-color of embed.js takes hex only
EMBED = (
	f'<div data-benchpress-floating data-url="{DEMO_EMBED}" data-label="Book a demo" data-color="{ACCENT}"></div>\n'
	'<script async src="/assets/benchpress_scheduler/embed.js"></script>\n'
)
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
	html, n = re.subn(f'href="{re.escape(DEMO_TO)}"', f'href="{DEMO_TO}" data-benchpress-popup data-url="{DEMO_EMBED}"', html)
	if not n:
		sys.exit("no Book a demo link found")
	if html.count("</body>") != 1:
		sys.exit("expected one </body> for the floating button and embed.js")
	html = html.replace("</body>", EMBED + "</body>")  # embed.js is a 'self' script: the nonce is for inline ones only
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
