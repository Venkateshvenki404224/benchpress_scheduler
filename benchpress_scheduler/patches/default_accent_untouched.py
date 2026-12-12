"""Plan 40 D-18, T-24: the default accent moved from the old teal to the colour in design/brand-defaults.json.

A Branding record that nobody touched (the old default name, short name and both old colours, no logo or favicon)
gets the new default colours. A record anybody named, recoloured or gave a logo keeps what it has. The same move
runs from setup/install.py `_run()` on every install and migrate, so this patch only makes sure an existing site
moves once even before its next after_migrate."""

from benchpress_scheduler.setup.install import move_untouched_default_accent


def execute():
	move_untouched_default_accent()
