"""The mail token dict: the one place a mail colour is written (plan 40 T-21, ux spec §8.1).

Mail clients do not read CSS variables or OKLCH, so the light values of ``frontend/src/design/tokens.css`` are
written here once in hex. The templates under ``templates/emails/`` read them from ``tok`` in their context and
hold no colour of their own. ``tests/test_mail_layout.py`` converts every ``--color-<name>`` of ``tokens.css``
``:root`` from OKLCH to sRGB and checks each value below within one 8-bit step per channel, so a token change
there fails the test until this dict follows.

Mail is light only (D-20): there are no dark values. The tenant colour is not here: the button fill and its text
come from ``notify/brand.py`` (``brand.primary_color``, ``brand.button_text_color``).
"""

from __future__ import annotations

# key = the token name after "--color-" in tokens.css
MAIL = {
	"paper": "#F8F5F1",  # the page around the card
	"paper-2": "#FEFDFA",  # the card
	"sunk": "#F1EDE8",  # the time well, the one tinted area
	"line": "#E1DDD8",  # card border and hairlines
	"ink": "#231F18",  # text and links
	"ink-2": "#5C574F",  # labels, the old time, fallback address, footer
	"accent": "#067764",  # default button fill when the tenant has no colour
	"accent-ink": "#F8FDFC",  # default button text on the default fill
	"focus": "#067764",  # a:focus-visible outline
	"edge": "#8A857E",  # not used by the mail: the secondary button border of templates/scheduler_not_allowed.html (T-24)
}


def mail_tokens() -> dict:
	"""A copy for one render context, so a template can never change the shared dict."""
	return dict(MAIL)
