"""The translations the Vue shells need, handed to the page as `window.__messages`.

Only text in this app's POT file is sent: Frappe's dictionary also holds every other app's strings and every
Translation record of the site, and the booking pages are open to guests."""

from functools import cache

import frappe
from babel.messages.pofile import read_po
from frappe.gettext.translate import get_pot_path
from frappe.translate import get_all_translations

from benchpress_scheduler.compat import print_language


@cache
def get_pot_keys() -> frozenset[str]:
	"""The lookup keys of locale/main.pot, `text` or `text:context`, as get_all_translations names them. A text with a
	context also counts without it: Frappe falls back to the plain translation."""
	try:
		with open(get_pot_path("benchpress_scheduler"), "rb") as file:
			catalog = read_po(file)
		messages = [m for m in catalog if m.id and isinstance(m.id, str)]  # a plural entry's id is a tuple
		return frozenset(m.id for m in messages) | {f"{m.id}:{m.context}" for m in messages if m.context}
	except Exception:
		# cached like a success, so it is logged once and a booking page still renders
		frappe.logger().error("Unable to read the translation template", exc_info=True)
		return frozenset()


def get_messages(lang: str) -> dict[str, str]:
	# Before 16.68 Frappe takes the country names it caches for `lang` from the request's own language, which on a
	# visitor's page is the browser's: switch to `lang` first, or every user of the site gets the wrong ones.
	with print_language(lang):
		translations = get_all_translations(lang)
	return {key: translations[key] for key in translations.keys() & get_pot_keys()}
