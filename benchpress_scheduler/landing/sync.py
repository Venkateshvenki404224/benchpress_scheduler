"""Rebuild the served product page from the design folder (the project's landing/index.html and landing/assets).

    python3 app/benchpress_scheduler/landing/sync.py <path to landing/>

The design stays the source; this writes landing/index.html of this package and copies its assets to
public/landing (served at /assets/benchpress_scheduler/landing/). The page is changed only where serving it from a
workspace needs it, so its look and behaviour stay as designed:

  * asset paths become absolute: the fonts and the logo are the app's own identical files (/assets/benchpress_scheduler/
    fonts, images/benchpress-scheduler.svg); everything else comes from /assets/benchpress_scheduler/landing/;
  * each inline <script> gets nonce="__CSP_NONCE__", which ProductPage replaces with the per-request nonce of the
    script policy (security/headers.py); three.js loads from this site, which script-src 'self' allows;
  * what belongs to the site becomes a mark or a block that landing/__init__.py fills on each request: the "Book a
    demo" links (relative, so they work on every hostname) with their popup and floating button (embed.js,
    docs/EMBED.md), the name, logo, favicon, headline and intro, "Powered by", and the price, install and source parts;
  * the comparison with another product's price goes: such a claim is out of date the day that price changes;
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
DEMO_LINK = (
	'<!--demo--><a class="btn btn-primary" href="__DEMO_URL__" data-benchpress-popup data-url="__DEMO_EMBED_URL__" '
	'data-title="__DEMO_LABEL__">__DEMO_LABEL__</a><!--/demo-->'
)
ACCENT = "#067764"  # --color-accent of the page as hex: data-color of embed.js takes hex only
FLOATING = (
	'<!--demo--><div data-benchpress-floating data-url="__DEMO_EMBED_URL__" data-label="__DEMO_LABEL__" '
	f'data-title="__DEMO_LABEL__" data-color="{ACCENT}"></div>\n'
	'<script async src="/assets/benchpress_scheduler/embed.js"></script><!--/demo-->\n'
)
GITHUB = "https://github.com/Venkateshvenki404224/benchpress_scheduler"
LOGO = "/assets/benchpress_scheduler/images/benchpress-scheduler.svg"
HEAD_STYLE = """<style>
.brand { min-width: 0; overflow-wrap: anywhere; }
.brand img { flex: none; object-fit: contain; }
.actions .btn { max-width: 100%; min-width: 0; padding-block: var(--space-xs); white-space: normal; line-height: 1.25; text-align: center; overflow-wrap: anywhere; }
.actions:not(:has(a)) { display: none; }
.hero .actions .btn-secondary:only-child { background: var(--color-accent); color: var(--color-accent-ink); border-color: transparent; }
.hero .actions .btn-secondary:only-child:hover { background: var(--color-accent-hover); }
.plan { grid-template-columns: minmax(0, 1fr); }
@media (min-width: 1025px) {
  .plan-main { grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: var(--space-2xl); }
  .plan-main > * { grid-column: 1; }
  .plan-main > .plan-list { grid-column: 2; grid-row: 1 / span 3; align-content: center; margin: 0; padding: 0 0 0 var(--space-2xl); border-top: 0; border-left: var(--rule-hair) solid var(--color-line); }
}
</style>
<!--demo--><style>
/* room for the floating button, so it never covers the footer or a focused link */
html { scroll-padding-bottom: 80px; }
.foot { padding-bottom: 96px; }
</style><!--/demo-->
</head>"""
# (what the design has, what the served page has, how often)
REPLACEMENTS = (
	(f'<a class="btn btn-primary" href="{DEMO_FROM}">Book a demo</a>', DEMO_LINK, 3),
	("<p>See it with your own team’s hours in a short call.</p>", "<!--demo--><p>See it with your own team’s hours in a short call.</p><!--/demo-->", 1),
	("</body>", FLOATING + "</body>", 1),
	("</head>", HEAD_STYLE, 1),
	("<title>Benchpress Scheduler: scheduling on your own server</title>", "<title>__BRAND_NAME__: __TITLE_HEADLINE__</title>", 1),
	(
		'content="Self-hosted booking links and team scheduling. Try how it works in your browser: book a time, change the rules, race fifty people for one slot."',
		'content="__META_DESCRIPTION__"',
		1,
	),
	(f'<link rel="icon" href="{LOGO}" type="image/svg+xml">', '<link rel="icon" href="__FAVICON__">', 1),
	('aria-label="Benchpress Scheduler, top of page"', 'aria-label="__BRAND_NAME__, top of page"', 1),
	(f'<img src="{LOGO}" alt="" width="28" height="28">Benchpress Scheduler</a>', '<img src="__BRAND_LOGO__" alt="" width="28" height="28">__BRAND_NAME__</a>', 1),
	(f'<img src="{LOGO}" alt="" width="36" height="36">Benchpress Scheduler</a>', '<img src="__BRAND_LOGO__" alt="" width="36" height="36">__BRAND_NAME__</a>', 1),
	('<h1 id="hero-title">Scheduling on your own server.</h1>', '<h1 id="hero-title">__HEADLINE__</h1>', 1),
	("<p>Booking links and team scheduling. Every booking stays in your database.</p>", "<p>__INTRO__</p>", 1),
	("<p>Powered by Benchpress. Free software", "<p><!--powered-->Powered by Benchpress. <!--/powered-->Free software", 1),
	('<li><a href="#pricing">Pricing</a></li>', '<!--software--><li><a href="#pricing">Pricing</a></li><!--/software-->', 1),
	("  <!-- pricing: one plan -->", "  <!--software--><!-- pricing: one plan -->", 1),
	('  <section class="closing"', '  <!--/software--><section class="closing"', 1),
	('<a class="feat-try" href="#install">Try it on this page</a>', '<!--software--><a class="feat-try" href="#install">Try it on this page</a><!--/software-->', 1),
)
# (what to match, what replaces it, how often)
PATTERNS = (
	(r'<a class="powered" .*?</a>', r"<!--powered-->\g<0><!--/powered-->", 2),
	(
		rf'(<!--/demo-->\s*)(<a class="btn btn-secondary" href="{re.escape(GITHUB)}">Source on GitHub</a>)',
		r"\1<!--software-->\2<!--/software-->",
		1,
	),
	# the price comparison: its panel, styles and script
	(r'\n *<div class="plan-calc js-only">.*?</p>\n *</div>(?=\n)', "", 1),
	(r"\n *(?:\.plan-calc|\.cmp)\b[^\n]*", "", 10),
	(r"\.plan-main, \.plan-calc \{", ".plan-main {", 1),
	(r"\n  /\* -+ pricing calculator -+ \*/\n.*?\n  \}\)\(\);\n", "", 1),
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
	if html.count(SIGN_IN) != 1:
		sys.exit("the navigation's last link moved: add Sign in by hand")
	html = html.replace(SIGN_IN, SIGN_IN + '\n        <li><a href="/login">Sign in</a></li>')
	for old, new, times in REPLACEMENTS:
		if html.count(old) != times:
			sys.exit(f"expected {times} of {old!r} (found {html.count(old)})")
		html = html.replace(old, new)
	for pattern, new, times in PATTERNS:
		html, n = re.subn(pattern, new, html, flags=re.DOTALL)
		if n != times:
			sys.exit(f"expected {times} of {pattern!r} (found {n})")
	if "benchpress.example.com" in html:
		sys.exit("a link to the placeholder domain is left")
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
