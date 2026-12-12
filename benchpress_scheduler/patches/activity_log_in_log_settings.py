"""Frappe's Log Settings clean-up now removes old Scheduler Jobs (hooks.py default_log_clearing_doctypes): its Scheduler
Job row takes the site's "Keep the activity log for" value. Safe to run more than once."""

import frappe

from benchpress_scheduler.benchpress_scheduler.doctype.scheduler_job.scheduler_job import set_log_retention


def execute():
	if frappe.db.exists("DocType", "Scheduler Settings"):
		set_log_retention(frappe.db.get_single_value("Scheduler Settings", "log_retention_days"))
