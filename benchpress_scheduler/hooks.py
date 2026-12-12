app_name = "benchpress_scheduler"
app_title = "Benchpress Scheduler"
app_publisher = "Benchpress"
app_description = "Scheduling for meetings and appointments"
app_email = "dev@benchpress.cloud"
app_license = "agpl-3.0"
app_logo_url = "/assets/benchpress_scheduler/images/benchpress-scheduler.svg"

# Bench enforces this range from pyproject.toml [tool.bench.frappe-dependencies]; tests/test_packaging.py keeps the two
# equal. 16.28 brings sendmail(redact_message_after_send=...), 16.50 a background job's own language in print_language.
required_frappe_version = ">=16.50.0,<17.0.0"

# The v16 apps screen (/apps) and the apps list in the Scheduler user menu (frappe.apps.get_apps).
add_to_apps_screen = [
	{
		"name": "benchpress_scheduler",
		"logo": "/assets/benchpress_scheduler/images/benchpress-scheduler.svg",
		"title": "Scheduler",
		"route": "/scheduler",
		"has_permission": "benchpress_scheduler.permissions.has_app_permission",
		"sequence_id": 100,
	}
]

# Installation: roles and defaults are created in code, idempotent (plan §8.3-11).
after_install = "benchpress_scheduler.setup.install.after_install"
after_migrate = "benchpress_scheduler.setup.install.after_migrate"
after_uninstall = "benchpress_scheduler.setup.install.after_uninstall"

# Routes served by the SPA shells (www pages arrive with T-07).
website_route_rules = [
	{"from_route": "/scheduler/<path:app_path>", "to_route": "scheduler"},
	{"from_route": "/book/<path:app_path>", "to_route": "book"},
]

# Desk gate: only Administrator and System Manager reach Desk (plan §9.3).
before_request = [
	"benchpress_scheduler.desk_gate.before_request",
	"benchpress_scheduler.api.public.before_request",
]
page_renderer = ["benchpress_scheduler.desk_gate.DeskGatePage", "benchpress_scheduler.landing.ProductPage"]
extend_bootinfo = ["benchpress_scheduler.desk_gate.refuse_desk_boot"]
get_website_user_home_page = "benchpress_scheduler.desk_gate.home_page"

# Response headers (plan §3.9)
after_request = ["benchpress_scheduler.security.headers.apply"]

# Branding on web pages
update_website_context = ["benchpress_scheduler.branding.update_website_context"]
clear_cache = ["benchpress_scheduler.branding.clear_cache"]

# DocType permission hooks, one pair per doctype of plan §2.4
permission_query_conditions = {
	"Scheduler Settings": "benchpress_scheduler.permissions.settings_query",
	"Scheduler Branding": "benchpress_scheduler.permissions.branding_query",
	"Scheduler Integration Settings": "benchpress_scheduler.permissions.integration_settings_query",
	"Scheduler Host": "benchpress_scheduler.permissions.host_query",
	"Scheduler Schedule": "benchpress_scheduler.permissions.schedule_query",
	"Scheduler Team": "benchpress_scheduler.permissions.team_query",
	"Scheduler Event Type": "benchpress_scheduler.permissions.event_type_query",
	"Scheduler Booking": "benchpress_scheduler.permissions.booking_query",
	"Scheduler Connection": "benchpress_scheduler.permissions.connection_query",
	"Scheduler Job": "benchpress_scheduler.permissions.job_query",
	"Scheduler Webhook": "benchpress_scheduler.permissions.webhook_query",
}

has_permission = {
	"Scheduler Settings": "benchpress_scheduler.permissions.settings_permission",
	"Scheduler Branding": "benchpress_scheduler.permissions.branding_permission",
	"Scheduler Integration Settings": "benchpress_scheduler.permissions.integration_settings_permission",
	"Scheduler Host": "benchpress_scheduler.permissions.host_permission",
	"Scheduler Schedule": "benchpress_scheduler.permissions.schedule_permission",
	"Scheduler Team": "benchpress_scheduler.permissions.team_permission",
	"Scheduler Event Type": "benchpress_scheduler.permissions.event_type_permission",
	"Scheduler Booking": "benchpress_scheduler.permissions.booking_permission",
	"Scheduler Connection": "benchpress_scheduler.permissions.connection_permission",
	"Scheduler Job": "benchpress_scheduler.permissions.job_permission",
	"Scheduler Webhook": "benchpress_scheduler.permissions.webhook_permission",
}

# R-09: mail held back while email was not set up is sent once an outgoing account is saved
# P-09: a saved or deleted booking, event type, host or team drops the cached report results
_REPORTS_CHANGED = {
	"on_update": "benchpress_scheduler.api.report_cache.clear",
	"on_trash": "benchpress_scheduler.api.report_cache.clear",
}
doc_events = {
	"Email Account": {
		# Frappe checks the mail server on save only when a password is set; check a no-sign-in relay too
		"validate": "benchpress_scheduler.notify.email_account.validate_relay",
		"on_update": "benchpress_scheduler.notify.delivery.on_email_account_change",
	},
	# without it Frappe's home page check clears home_page = product on the save that turns the page on
	"Website Settings": {"before_validate": "benchpress_scheduler.landing.allow_home_page"},
	"Scheduler Booking": _REPORTS_CHANGED,
	"Scheduler Event Type": _REPORTS_CHANGED,
	"Scheduler Host": _REPORTS_CHANGED,
	"Scheduler Team": _REPORTS_CHANGED,
}

scheduler_events = {
	"cron": {
		"* * * * *": ["benchpress_scheduler.jobs.tasks.sweep"],
		"*/5 * * * *": ["benchpress_scheduler.engine.tasks.every_five_minutes"],
	},
	"daily": ["benchpress_scheduler.jobs.tasks.remove_expired_handoffs"],
}

default_log_clearing_doctypes = {"Scheduler Job": [7]}

# Account emails in the Scheduler look (notify/account_mail.py): the templates read the brand through this method, and
# the welcome / set-password email gets the workspace's subject.
jinja = {"methods": ["benchpress_scheduler.notify.account_mail.bp_account_mail"]}
welcome_email = "benchpress_scheduler.notify.account_mail.welcome_subject"
