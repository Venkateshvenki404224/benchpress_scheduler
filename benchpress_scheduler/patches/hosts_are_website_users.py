"""SEC-09: hosts and Scheduler Admins never use Desk, so they are Website Users, not System Users.

A System User gets Frappe's whole REST surface through the automatic "Desk User" role (the user list, roles, Notes,
ToDos, Events), may upload any file type, and sees Python tracebacks on errors. The app's own API checks its own
roles and works the same for a Website User; Desk was already closed to them by the desk gate.

This patch switches the two app roles off for Desk and moves every existing user whose only desk roles were these to
Website User. A user who also has a desk role of their own (System Manager, for one) stays a System User."""


from benchpress_scheduler.setup.install import ensure_roles, refresh_user_types


def execute():
	ensure_roles()
	refresh_user_types()
