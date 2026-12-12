"""A host is on a booking once (the booking validates it): remove any second row of the same host that older data may
hold, keeping the first, so the booking lists and reports count each booking once per host."""

import frappe
from frappe.query_builder.functions import Count, Min


def execute():
	host_row = frappe.qb.DocType("Scheduler Booking Host")
	twice = (
		frappe.qb.from_(host_row)
		.select(host_row.parent, host_row.host, Min(host_row.idx).as_("first_idx"))
		.where(host_row.parenttype == "Scheduler Booking")
		.groupby(host_row.parent, host_row.host)
		.having(Count("*") > 1)
		.run(as_dict=True)
	)
	for row in twice:
		(
			frappe.qb.from_(host_row)
			.delete()
			.where(host_row.parenttype == "Scheduler Booking")
			.where(host_row.parent == row.parent)
			.where(host_row.host == row.host)
			.where(host_row.idx > row.first_idx)
		).run()
