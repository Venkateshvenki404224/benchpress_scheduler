"""Assignment rules (plan §3, A-01): every round robin event type made before `assignment_method` existed
takes turns in order (Round Robin), which is how it is explained to hosts from now on.

Idempotent: only rows whose method is empty or not one of the two methods change, so a type that was
already set to Load Balancing keeps it when the patch runs again.
"""

import frappe

METHODS = ("Round Robin", "Load Balancing")


def execute():
	if not frappe.db.has_column("Scheduler Event Type", "assignment_method"):
		return
	frappe.db.sql(
		"""
		update `tabScheduler Event Type`
		set assignment_method = 'Round Robin'
		where kind = 'Round robin'
			and (assignment_method is null or assignment_method not in %(methods)s)
		""",
		{"methods": METHODS},
	)
