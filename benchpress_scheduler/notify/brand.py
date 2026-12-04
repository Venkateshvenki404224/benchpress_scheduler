"""Brand colour helpers for mail (Python twin of the frontend brand.js rule).

Rules (docs/45-design-notes.md section 8): button text gets 4.5:1 against the
fill (white or #0E1726); a text link in the brand colour is darkened until it
has 4.5:1 on white. Pure functions, no Frappe import, safe to unit test.
"""
import re

DEFAULT_PRIMARY = "#0F766E"
INK = "#0E1726"
WHITE = "#FFFFFF"
_HEX = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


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


def luminance(hex_color):
    def chan(c):
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (chan(c) for c in _rgb(hex_color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def button_text_color(fill):
    """White or ink, whichever contrasts more with the fill (4.5:1 for brand colours)."""
    fill = safe_hex(fill)
    return WHITE if contrast(fill, WHITE) >= contrast(fill, INK) else INK


def link_color(color, background=WHITE, minimum=4.5):
    """Darken the colour step by step until it reaches the minimum contrast."""
    color = safe_hex(color)
    r, g, b = _rgb(color)
    for _ in range(40):
        out = "#%02X%02X%02X" % (r, g, b)
        if contrast(out, background) >= minimum:
            return out
        r, g, b = (int(c * 0.93) for c in (r, g, b))
    return INK


def mail_brand(brand):
    """Return the `brand` dict for the mail templates with safe, derived colours.

    Input keys: name, logo_url, primary_color, footer_text, show_powered_by.
    Output adds: primary_color (validated), button_text_color, link_color.
    """
    brand = brand or {}
    primary = safe_hex(brand.get("primary_color"))
    return {
        "name": brand.get("name") or "Benchpress Scheduler",
        "logo_url": brand.get("logo_url") or "",
        "primary_color": primary,
        "button_text_color": button_text_color(primary),
        "link_color": link_color(primary),
        "footer_text": brand.get("footer_text") or "",
        "show_powered_by": bool(brand.get("show_powered_by")),
    }
