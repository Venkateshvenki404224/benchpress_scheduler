"""Brand colour helpers for mail: the Python twin of ``frontend/src/design/brand.js`` ``brandPalette`` (plan 40 T-22).

A tenant gives one colour. The mail uses it once, as the primary button fill, and derives the rest with the tenant
rule of app/DESIGN.md (Rulings, "Tenant colour"), so no colour can make text unreadable:

- fill    the button fill: 3:1 against paper, paper-2 (the card) and sunk (the time well), WCAG 1.4.11.
- fg      the button label: the near-white ``on_fill`` when it reaches 4.5:1 on the fill, else the light ink; when
          neither does, the fill is darkened until the near-white does.
- text    tenant-coloured text and links: 4.5:1 against paper, paper-2 and sunk (the details background).
- light   the soft tint; ``strong`` reads 4.5:1 on it and on the grounds.

The mail button differs in one point (``mail_fill``): its label is always the near-white, and a light fill is
darkened until that label reads 4.5:1, so a client that forces dark mode cannot leave a light label on a light fill.

Every candidate keeps the tenant's OKLCH hue and chroma (chroma lowered 0.002 at a time only while outside sRGB),
moves its lightness in 0.005 steps and is rounded to 8-bit hex before it is measured, exactly as brand.js does, so
both sides give the same colours for ``design/brand-vectors.json`` (tests/test_mail_brand.py, the vitest of brand.js).
Contrast is WCAG 2.2 relative luminance on sRGB (https://www.w3.org/TR/WCAG22/#dfn-relative-luminance).

The grounds, the inks and the default colour come from ``design/brand-defaults.json``. Pure functions, no Frappe
import, safe to unit test. The mail is light only (D-20): ``mail_brand`` uses the light palette.
"""

from __future__ import annotations

import json
import math
import os
import re

_DEFAULTS_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "design", "brand-defaults.json")
with open(_DEFAULTS_PATH) as _f:
	DEFAULTS = json.load(_f)

DEFAULT_PRIMARY = DEFAULTS["primary_color"].upper()
DEFAULT_ACCENT = DEFAULTS["accent_color"].upper()  # its lighter tint; branding.py and setup/install.py read both from here
SURFACES = DEFAULTS["surfaces"]
ON_FILL = DEFAULTS["on_fill"].upper()
INK = SURFACES["light"]["ink"].upper()  # the light ink: the button label when the near-white does not read
CARD = SURFACES["light"]["paper-2"].upper()
# Pure black and pure white never appear in a mail (ux spec §8.1); the extreme fallbacks map to the inks instead.
PURE = {"#000000": INK, "#FFFFFF": CARD}
_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

TEXT_MIN = 4.5  # WCAG 2.2 1.4.3
EDGE_MIN = 3.0  # WCAG 2.2 1.4.11


# --------------------------------------------------------------------------- hex and contrast


def safe_hex(value, fallback=DEFAULT_PRIMARY):
	"""Return a normalised #RRGGBB colour, or the fallback for anything else."""
	value = (value or "").strip() if isinstance(value, str) else ""
	if not _HEX.match(value):
		return fallback
	if len(value) == 4:
		value = "#" + "".join(c * 2 for c in value[1:])
	return value.upper()


def _rgb(hex_color):
	h = hex_color.lstrip("#")
	return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))


def _js_round(x: float) -> int:
	"""Math.round: halves go up, as brand.js rounds (Python's round() goes to even)."""
	return math.floor(x + 0.5)


def _to_hex(channels) -> str:
	return "#" + "".join("%02X" % _js_round(max(0.0, min(255.0, v))) for v in channels)


def luminance(hex_color):
	def chan(c):
		c = c / 255
		return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

	r, g, b = (chan(c) for c in _rgb(hex_color))
	return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
	la, lb = luminance(a), luminance(b)
	hi, lo = max(la, lb), min(la, lb)
	return (hi + 0.05) / (lo + 0.05)


# --------------------------------------------------------------------------- OKLCH (CSS Color 4, D65), as brand.js

_LIN_SRGB_TO_XYZ = (
	(506752 / 1228815, 87881 / 245763, 12673 / 70218),
	(87098 / 409605, 175762 / 245763, 12673 / 175545),
	(7918 / 409605, 87881 / 737289, 1001167 / 1053270),
)
_XYZ_TO_LMS = (
	(0.819022437996703, 0.3619062600528904, -0.1288737815209879),
	(0.0329836539323885, 0.9292868615863434, 0.0361446663506424),
	(0.0481771893596242, 0.2642395317527308, 0.6335478284694309),
)
_LMSG_TO_OKLAB = (
	(0.210454268309314, 0.7936177747023054, -0.0040720430116193),
	(1.9779985324311684, -2.42859224204858, 0.450593709617411),
	(0.0259040424655478, 0.7827717124575296, -0.8086757549230774),
)


def _inverse3(m):
	"""Inverse of a 3x3 matrix (cofactors over the determinant), the same operations in the same order as brand.js."""
	(a, b, c), (d, e, f), (g, h, i) = m
	A = e * i - f * h
	B = -(d * i - f * g)
	C = d * h - e * g
	det = a * A + b * B + c * C
	return (
		(A / det, -(b * i - c * h) / det, (b * f - c * e) / det),
		(B / det, (a * i - c * g) / det, -(a * f - c * d) / det),
		(C / det, -(a * h - b * g) / det, (a * e - b * d) / det),
	)


_XYZ_TO_LIN_SRGB = _inverse3(_LIN_SRGB_TO_XYZ)
_LMS_TO_XYZ = _inverse3(_XYZ_TO_LMS)
_OKLAB_TO_LMSG = _inverse3(_LMSG_TO_OKLAB)


def _mul(m, v):
	return tuple(row[0] * v[0] + row[1] * v[1] + row[2] * v[2] for row in m)


def _to_linear(c):
	return c / 12.92 if abs(c) <= 0.04045 else math.copysign(((abs(c) + 0.055) / 1.055) ** 2.4, c)


def _to_gamma(c):
	return c * 12.92 if abs(c) <= 0.0031308 else math.copysign(1.055 * abs(c) ** (1 / 2.4) - 0.055, c)


def hex_to_oklch(hex_color):
	"""'#RRGGBB' -> (l, c, h): l in 0..1, c chroma, h hue in degrees (0 for a grey)."""
	rgb = _rgb(safe_hex(hex_color))
	lms = tuple(math.cbrt(v) for v in _mul(_XYZ_TO_LMS, _mul(_LIN_SRGB_TO_XYZ, [_to_linear(v / 255) for v in rgb])))
	lightness, a, b = _mul(_LMSG_TO_OKLAB, lms)
	chroma = math.sqrt(a * a + b * b)
	hue = 0.0 if chroma < 1e-7 else (math.atan2(b, a) * 180 / math.pi + 360) % 360
	return lightness, chroma, hue


def _oklch_to_rgb(lightness, chroma, hue):
	r = hue * math.pi / 180
	lms = tuple(v * v * v for v in _mul(_OKLAB_TO_LMSG, (lightness, chroma * math.cos(r), chroma * math.sin(r))))
	return tuple(_to_gamma(v) * 255 for v in _mul(_XYZ_TO_LIN_SRGB, _mul(_LMS_TO_XYZ, lms)))


def _in_gamut(lightness, chroma, hue):
	return all(-0.5 <= v <= 255.5 for v in _oklch_to_rgb(lightness, chroma, hue))


def _oklch_at(lightness, chroma, hue):
	"""A colour at OKLCH lightness `lightness`, hue kept; chroma lowered 0.002 at a time only while outside sRGB."""
	lightness = max(0.0, min(1.0, lightness))
	while chroma > 0 and not _in_gamut(lightness, chroma, hue):
		chroma = max(0.0, chroma - 0.002)
	return _to_hex(_oklch_to_rgb(lightness, chroma, hue))


def _move_until(hex_color, direction, ok):
	"""Move the OKLCH lightness in 0.005 steps (direction -1 darker, +1 lighter), hue and chroma kept, until ok()."""
	if ok(hex_color):
		return hex_color
	lightness, chroma, hue = hex_to_oklch(hex_color)
	for i in range(1, 201):
		step = lightness + direction * 0.005 * i
		candidate = _oklch_at(step, chroma, hue)
		if ok(candidate):
			return candidate
		if step <= 0 or step >= 1:
			break
	return "#000000" if direction < 0 else "#FFFFFF"


# --------------------------------------------------------------------------- the tenant rule


def brand_palette(primary, mode="light"):
	"""Derived palette for one tenant colour in one mode: {fill, fg, text, light, strong, ring}, every value
	'#RRGGBB'. The same rule and the same output as brand.js brandPalette."""
	base = safe_hex(primary)
	s = SURFACES["dark" if mode == "dark" else "light"]
	grounds = [s["paper"], s["paper-2"], s["sunk"]]
	out = 1 if mode == "dark" else -1  # the direction that adds contrast against the grounds

	def on_all(minimum, extra=()):
		return lambda x: all(contrast(x, g) >= minimum for g in [*grounds, *extra])

	fill = _move_until(base, out, on_all(EDGE_MIN))
	fg = ON_FILL
	if contrast(ON_FILL, fill) < TEXT_MIN:
		if contrast(INK, fill) >= TEXT_MIN:
			fg = INK
		else:
			fill = _move_until(fill, -1, lambda x: contrast(ON_FILL, x) >= TEXT_MIN)
	text = _move_until(base, out, on_all(TEXT_MIN))
	_, chroma, hue = hex_to_oklch(base)
	light = _oklch_at(0.27, min(chroma, 0.04), hue) if mode == "dark" else _oklch_at(0.95, min(chroma, 0.03), hue)
	strong = _move_until(base, out, on_all(TEXT_MIN, [light]))
	return {"fill": fill, "fg": fg, "text": text, "light": light, "strong": strong, "ring": text}


def button_text_color(fill):
	"""The label colour on a button fill (the tenant rule's `fg`)."""
	return brand_palette(fill)["fg"]


def link_color(color):
	"""A tenant-coloured link: 4.5:1 on paper, the card and the time well (the tenant rule's `text`)."""
	return brand_palette(color)["text"]


def _not_pure(hex_color):
	return PURE.get(hex_color, hex_color)


def logo_box(width, height, max_height=32, max_width=160):
	"""(width, height) attributes for the mail logo: at most 32 px tall and 160 px wide, aspect kept. Classic Outlook
	sizes an image from these attributes only. Unknown size: (max_width, max_height), and the CSS keeps the aspect
	in every other client (width:auto)."""
	try:
		width, height = float(width or 0), float(height or 0)
	except (TypeError, ValueError):
		width = height = 0.0
	if width <= 0 or height <= 0:
		return max_width, max_height
	scale = min(max_height / height, max_width / width, 1.0)
	return max(1, _js_round(width * scale)), max(1, _js_round(height * scale))


def mail_fill(primary):
	"""(fill, label) of the mail button: the tenant rule, then always the near-white label (finding email 2, T-53).

	A mail client that forces dark (Gmail and Outlook apps, Chromium's auto dark) lightens dark text and leaves a mid
	fill as it is, so the tenant rule's dark-ink label on a light fill (amber) fell to 3.3:1 there. A light fill is
	therefore darkened, hue and chroma kept, until the near-white label reads 4.5:1 on it; a dark label never ships.
	The app keeps brand.js's rule: only the mail needs this."""
	palette = brand_palette(primary, "light")
	fill = palette["fill"]
	if contrast(ON_FILL, fill) < TEXT_MIN:
		fill = _move_until(fill, -1, lambda x: contrast(ON_FILL, x) >= TEXT_MIN)
	return fill, ON_FILL


def mail_brand(brand):
	"""Return the `brand` dict for the mail templates with safe, derived colours.

	Input keys: name, logo_url, logo_plated (logo_url is the logo drawn on its plate, notify/mail.plated_logo),
	logo_dark_url, logo_size ((w, h) in px, optional; the shown size when plated), primary_color, footer_text,
	show_powered_by. Output: name, logo_url, logo_plated, logo_dark_url, logo_width, logo_height, primary_color (the
	button fill after the mail rule), button_text_color, link_color, footer_text, show_powered_by.
	"""
	brand = brand or {}
	palette = brand_palette(brand.get("primary_color"), "light")
	fill, fill_text = mail_fill(brand.get("primary_color"))
	plated = bool(brand.get("logo_url") and brand.get("logo_plated") and brand.get("logo_size"))
	if plated:  # the plate is part of the image: its size is already the shown size (the logo box plus 8 px around)
		logo_width, logo_height = (max(1, int(v)) for v in brand["logo_size"])
	else:
		logo_width, logo_height = logo_box(*(brand.get("logo_size") or (0, 0)))
	return {
		"name": brand.get("name") or "Benchpress Scheduler",
		"logo_url": brand.get("logo_url") or "",
		"logo_plated": plated,
		"logo_dark_url": (brand.get("logo_dark_url") or "") if brand.get("logo_url") else "",
		"logo_width": logo_width,
		"logo_height": logo_height,
		"primary_color": _not_pure(fill),
		"button_text_color": _not_pure(fill_text),
		"link_color": _not_pure(palette["text"]),
		"footer_text": brand.get("footer_text") or "",
		"show_powered_by": bool(brand.get("show_powered_by")),
	}
