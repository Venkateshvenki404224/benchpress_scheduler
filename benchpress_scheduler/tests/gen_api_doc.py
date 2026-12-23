"""Writes docs/API.md and docs/openapi.json from contract_spec and the DocType JSON files.

Run from the app folder: python -m benchpress_scheduler.tests.gen_api_doc

Plain Python: no Frappe, no bench, no site, and no method is called. CI runs it and fails when the files differ from
the committed ones, so the same input must give the same bytes."""

import ast
import json
import pathlib
from urllib.parse import urlencode

from benchpress_scheduler.tests.contract_spec import ERRORS, GUEST_LIMITS, PUBLISHED, REST, SPEC

APP_DIR = pathlib.Path(__file__).resolve().parent.parent
DOCTYPE_DIR = APP_DIR / "benchpress_scheduler" / "doctype"
DOCS_DIR = APP_DIR.parent / "docs"
BASE = "/api/method/benchpress_scheduler.api"
JSON_TYPES = {"str": "string", "int": "integer", "bool": "boolean", "dict": "object", "list": "array"}
# a preview flag of the app's own screens and the booking form's honeypot: never part of the reference
NEVER_PUBLISHED = {"preview", "website"}
WHO = {
	"guest": "Anyone, no sign-in (rate limited)",
	"HA": "Scheduler Host or Scheduler Admin",
	"A": "Scheduler Admin",
	"SM": "System Manager",
}
GROUPS = {
	"public": ("Invitee methods", "No sign-in. These are what a booking page calls."),
	"host": (
		"Host methods",
		(
			"For Scheduler Hosts and Scheduler Admins. A method that takes `uid` works on a booking you can see: one "
			"you are on, one of a team you manage, or any if you are an admin. Another booking is `FORBIDDEN`, an "
			"unknown `uid` is `NOT_FOUND`."
		),
	),
	"reports": ("Report methods", "For Scheduler Hosts and Scheduler Admins, on a booking you can see."),
}
ERROR_MEANINGS = {
	"INVALID": "A value is wrong, or the booking cannot be changed this way",
	"FORBIDDEN": "You may not do this",
	"NOT_FOUND": "No such event type, booking or token",
	"SLOT_TAKEN": "The time is no longer free",
	"EMAIL_CAP": "This email address already has the most bookings allowed",
	"OUTSIDE_WINDOW": "The time is too soon or too far ahead",
	"NOT_CONFIGURED": "The workspace has not set up what the method needs",
	"RATE_LIMITED": "Too many requests",
}
PERMISSIONS = ("read", "write", "create", "delete")


def get_parameters(signature: str) -> list[dict]:
	"""The parameters of an argument list written as in contract_spec.SPEC."""
	arguments = ast.parse(f"def method({signature}): pass").body[0].args
	defaults = [None] * (len(arguments.args) - len(arguments.defaults)) + arguments.defaults
	parameters = []
	for argument, default in zip(arguments.args, defaults, strict=True):
		annotation = ast.unparse(argument.annotation) if argument.annotation else ""
		parameters.append(
			{
				"name": argument.arg,
				"annotation": annotation,
				"required": default is None,
				"default": None if default is None else ast.literal_eval(default),
			}
		)
	return parameters


def get_methods() -> list[dict]:
	"""The published SPEC rows in SPEC order, with their PUBLISHED entry and the parameters the reference shows."""
	unknown = set(PUBLISHED) - {(module, name) for module, name, *_row in SPEC}
	if unknown:
		raise ValueError(f"PUBLISHED names methods that are not in SPEC: {sorted(unknown)}")
	methods = []
	for module, name, verbs, who, signature, sample in SPEC:
		entry = PUBLISHED.get((module, name))
		if not entry:
			continue
		parameters = get_parameters(signature)
		names = {parameter["name"] for parameter in parameters}
		for field in ("hidden_params", "get_omits"):
			missing = set(entry[field]) - names
			if missing:
				raise ValueError(f"{module}.{name}: {field} names {sorted(missing)}, which it does not take")
		parameters = [parameter for parameter in parameters if parameter["name"] not in entry["hidden_params"]]
		for parameter in parameters:
			if parameter["name"] in NEVER_PUBLISHED:
				raise ValueError(f"{module}.{name}: {parameter['name']} must be in hidden_params")
			if parameter["annotation"] not in JSON_TYPES:
				raise ValueError(f"{module}.{name}: unknown annotation on {parameter['name']}")
		methods.append(
			{**entry, "module": module, "name": name, "verbs": verbs, "who": who, "parameters": parameters, "sample": sample}
		)
	return methods


def get_doctype_roles() -> dict[str, str]:
	"""{doctype: its default permissions at level 0} for every doctype that is not a child table."""
	roles = {}
	for path in sorted(DOCTYPE_DIR.glob("*/*.json")):
		doctype = json.loads(path.read_text(encoding="utf-8"))
		if doctype.get("doctype") != "DocType" or doctype.get("istable"):
			continue
		roles[doctype["name"]] = "<br>".join(
			f"{row['role']}: {', '.join(right for right in PERMISSIONS if row.get(right))}"
			for row in doctype["permissions"]
			if not row.get("permlevel")
		)
	missing, extra = set(roles) - set(REST), set(REST) - set(roles)
	if missing or extra:
		raise ValueError(f"REST is missing {sorted(missing)} and names unknown {sorted(extra)}")
	return roles


# -- OpenAPI ----------------------------------------------------------------------------------------------------------


def get_property(parameter: dict) -> dict:
	schema = {"type": JSON_TYPES[parameter["annotation"]]}
	if not parameter["required"]:
		schema["default"] = parameter["default"]
	return schema


def get_answer_schema(variant: dict) -> dict:
	schema = {"type": "object", "properties": {key: {} for key in variant["keys"]}, "required": list(variant["keys"])}
	if variant["shape"] == "list":
		schema = {"type": "array", "items": schema}
	if variant["when"]:
		schema["title"] = variant["when"].replace("`", "")
	return schema


def get_operation(method: dict, verb: str) -> dict:
	answers = [get_answer_schema(variant) for variant in method["returns"]]
	message = answers[0] if len(answers) == 1 else {"anyOf": answers}
	description = f"Who may call it: {WHO[method['who']]}."
	if method["note"]:
		description += f"\n\n{method['note']}"
	suffix = f".{verb.lower()}" if len(method["verbs"]) > 1 else ""
	operation = {
		"operationId": f"{method['module']}.{method['name']}{suffix}",
		"summary": method["summary"],
		"description": description,
		"tags": [method["module"]],
		"security": [] if method["who"] == "guest" else [{"token": []}],
		"responses": {
			"200": {
				"description": "The answer is under `message`.",
				"content": {
					"application/json": {
						"schema": {"type": "object", "required": ["message"], "properties": {"message": message}}
					}
				},
			},
			"default": {"$ref": "#/components/responses/Error"},
		},
	}
	parameters = method["parameters"]
	if verb == "GET":
		operation["parameters"] = [
			{"name": parameter["name"], "in": "query", "required": parameter["required"], "schema": get_property(parameter)}
			for parameter in parameters
			if parameter["name"] not in method["get_omits"]
		]
		return operation
	body = {"type": "object", "properties": {parameter["name"]: get_property(parameter) for parameter in parameters}}
	required = [parameter["name"] for parameter in parameters if parameter["required"]]
	if required:
		body["required"] = required
	operation["requestBody"] = {"required": bool(required), "content": {"application/json": {"schema": body}}}
	return operation


def get_openapi(methods: list[dict]) -> dict:
	codes = ", ".join(f"{code} ({status})" for code, status in ERRORS.items())
	return {
		"openapi": "3.1.0",
		"info": {
			"title": "Benchpress Scheduler API",
			"version": "1",
			"description": "The methods of Benchpress Scheduler that stay stable from version 1.0.0. Generated from the app's contract spec.",
		},
		"servers": [{"url": "https://{site}", "variables": {"site": {"default": "your-site.example.com"}}}],
		"tags": [{"name": module, "description": title} for module, (title, _intro) in GROUPS.items()],
		"paths": {
			f"{BASE}.{method['module']}.{method['name']}": {
				verb.lower(): get_operation(method, verb) for verb in method["verbs"]
			}
			for method in methods
		},
		"components": {
			"securitySchemes": {
				"token": {
					"type": "apiKey",
					"in": "header",
					"name": "Authorization",
					"description": "`token <api_key>:<api_secret>`, the API keys of a Frappe user.",
				}
			},
			"responses": {
				"Error": {
					"description": f"An error. Branch on the HTTP status first. `sched_error` codes and their statuses: {codes}.",
					"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}},
				}
			},
			"schemas": {
				"Error": {
					"type": "object",
					"properties": {
						"sched_error": {"type": "object", "properties": {"code": {"type": "string"}, "data": {"type": "object"}}},
						"exc_type": {"type": "string"},
					},
				}
			},
		},
	}


# -- Markdown ---------------------------------------------------------------------------------------------------------


def format_table(header: tuple, rows: list[tuple]) -> list[str]:
	lines = [header, ("---",) * len(header), *rows]
	return [*("| " + " | ".join(cells) + " |" for cells in lines), ""]


def format_keys(variant: dict) -> str:
	keys = [f"`{key}`" for key in variant["keys"]]
	shape = "a list; each item has" if variant["shape"] == "list" else "an object with"
	return f"{shape} {', '.join(keys)}"


def format_answer(method: dict) -> list[str]:
	variants = method["returns"]
	if len(variants) == 1:
		return [f"Answers {format_keys(variants[0])}.", ""]
	return [*(f"- {variant['when']}: {format_keys(variant)}." for variant in variants), ""]


def format_parameter(method: dict, parameter: dict) -> tuple:
	if parameter["required"]:
		need = "required"
	else:
		need = f"optional, default `{json.dumps(parameter['default'])}`"
	if parameter["name"] in method["get_omits"]:
		need += ", POST only"
	return (f"`{parameter['name']}`", JSON_TYPES[parameter["annotation"]], need)


def format_request(method: dict) -> list[str]:
	path = f"{BASE}.{method['module']}.{method['name']}"
	headers = [] if method["who"] == "guest" else ["Authorization: token <api_key>:<api_secret>"]
	if "GET" in method["verbs"]:
		query = urlencode(method["sample"], safe="/:")
		lines = [f"GET {path}?{query}" if query else f"GET {path}", *headers]
	else:
		lines = [f"POST {path}", *headers, "Content-Type: application/json", "", json.dumps(method["sample"])]
	return ["```http", *lines, "```", ""]


def format_method(method: dict) -> list[str]:
	lines = [
		f"### `{method['module']}.{method['name']}`",
		"",
		method["summary"],
		"",
		f"{' or '.join(method['verbs'])}. Who: {WHO[method['who']]}.",
		"",
	]
	if method["parameters"]:
		lines += format_table(
			("Parameter", "Type", "Required or default"), [format_parameter(method, parameter) for parameter in method["parameters"]]
		)
	lines += format_request(method)
	lines += format_answer(method)
	if method["note"]:
		lines += [method["note"], ""]
	return lines


def format_introduction() -> list[str]:
	return [
		"# API reference",
		"",
		"<!-- Generated by benchpress_scheduler/tests/gen_api_doc.py. Do not edit: change contract_spec.py and run it again. -->",
		"",
		(
			"For connecting another tool to Benchpress Scheduler. The methods with a section of their own here are **stable**: "
			"[What stays stable](STABILITY.md) says what that means and from which version. The same methods are in "
			"[openapi.json](openapi.json) (OpenAPI 3.1). To be told about bookings instead of asking, use "
			"[webhooks](WEBHOOKS.md)."
		),
		"",
		"- [Calling a method](#calling-a-method), [answers](#answers), [errors](#errors), [limits](#limits)",
		"- [Invitee methods](#invitee-methods), [host methods](#host-methods), [report methods](#report-methods)",
		"- [Documents over Frappe REST](#documents-over-frappe-rest), [internal methods](#internal-methods)",
		"",
		"## Calling a method",
		"",
		f"A method lives at `https://your-site.example.com{BASE}.<module>.<method>`. Send the parameters of a GET in the query string and those of a POST as a JSON body. A parameter the method does not know is ignored.",
		"",
		(
			"Invitee methods need no sign-in. Every other method needs the API key and secret of a Frappe user with "
			"the role, in the header `Authorization: token <api_key>:<api_secret>`. A System Manager makes them on the "
			"user in Desk (API Access, Generate Keys). Hosts cannot make their own keys yet "
			"([#41](https://github.com/Venkateshvenki404224/benchpress_scheduler/issues/41)). A System Manager may "
			"call every stable method."
		),
		"",
		"A method's answer is under `message`:",
		"",
		"```json",
		'{"message": {"month": "2026-12", "duration_minutes": 30, "slots": [{"start": "2026-12-08T05:30:00Z"}]}}',
		"```",
		"",
		"## Answers",
		"",
		"Each method says whether `message` is an object or a list, and names the keys present in every answer.",
		"",
		"Value types are not described yet, and nested objects only where a note names their keys. The type of a listed key will not change without notice. New keys may appear; ignore keys you do not know.",
		"",
	]


def format_errors() -> list[str]:
	return [
		"## Errors",
		"",
		"An error answer has no `message`. The app's own errors usually have `sched_error` at the top level. Branch on the HTTP status first. A 500 from an invitee method also carries `INVALID`. A 429 may come without `sched_error`.",
		"",
		"```json",
		'{"sched_error": {"code": "NOT_FOUND", "data": {}}, "exc_type": "DoesNotExistError"}',
		"```",
		"",
		*format_table(
			("Code", "HTTP status", "Meaning"),
			[(f"`{code}`", str(status), ERROR_MEANINGS[code]) for code, status in ERRORS.items()],
		),
		(
			"Frappe itself answers some failures, without `sched_error`: a wrong API key or secret (401), a wrong HTTP "
			"method or no API key on a method that needs one (403), a parameter of the wrong type (417), a missing "
			"`event_ref` (417), and a missing parameter of a host or report method (500)."
		),
		"",
	]


def format_limits() -> list[str]:
	rows = [
		(f"`{name}`", f"{per_ip:,}", f"{per_link:,}" if per_link else "no limit")
		for name, (per_ip, per_link) in GUEST_LIMITS.items()
	]
	return [
		"## Limits",
		"",
		"The invitee methods are limited per hour. A site can scale every number.",
		"",
		*format_table(("Method", "Per IP address", "Per event link, all callers together"), rows),
		(
			"The methods that take a manage token also count per token. `create_booking` has further spam limits: per "
			"email address, per email address with one host or team, and for requests without a valid `form_stamp`. "
			"[Running in production](OPERATIONS.md) describes them."
		),
		"",
		"With Turnstile on, a server-side client cannot create bookings.",
		"",
		"The body of a POST to an invitee method is at most 32 KB.",
		"",
	]


def format_rest(roles: dict[str, str]) -> list[str]:
	rows = [(f"`{doctype}`", access, rule, roles[doctype]) for doctype, (access, rule) in REST.items()]
	rows.append(("Child tables", "", "Through the parent", ""))
	return [
		"## Documents over Frappe REST",
		"",
		(
			"Profiles, schedules, event types, teams and settings are read and saved with "
			"[Frappe's REST API](https://docs.frappe.io/framework/user/en/api/rest) at `/api/resource/<DocType>`, with "
			"the same `Authorization` header. The app's permission rules apply. Admins here are Scheduler Admins and "
			"System Managers. DocType fields are not covered by the [stability rule](STABILITY.md)."
		),
		"",
		*format_table(("DocType", "Access", "Rule", "Roles (default permissions)"), rows),
		"A write to a field your role may not change is normally ignored without an error: Frappe answers 200 with the stored value, so read the answer back. Moving an event type to an owner you do not manage is refused with 403.",
		"",
	]


def format_internal() -> list[str]:
	rows = [
		(f"`{module}.{name}`", ", ".join(verbs), WHO[who])
		for module, name, verbs, who, *_row in SPEC
		if (module, name) not in PUBLISHED
	]
	return [
		"## Internal methods",
		"",
		"These are used by the app's own screens and may change in any release. Do not build on them.",
		"",
		*format_table(("Method", "HTTP", "Who"), rows),
		"Not listed: the Frappe methods the app overrides, the address Google redirects back to, and the demo data reset.",
	]


def get_markdown(methods: list[dict], roles: dict[str, str]) -> str:
	lines = [*format_introduction(), *format_errors(), *format_limits()]
	for module, (title, intro) in GROUPS.items():
		lines += [f"## {title}", "", intro, ""]
		for method in methods:
			if method["module"] == module:
				lines += format_method(method)
	lines += [*format_rest(roles), *format_internal()]
	return "\n".join(lines) + "\n"


def main():
	methods, roles = get_methods(), get_doctype_roles()
	files = {
		"API.md": get_markdown(methods, roles),
		"openapi.json": json.dumps(get_openapi(methods), indent=2, sort_keys=True) + "\n",
	}
	for filename, text in files.items():
		(DOCS_DIR / filename).write_text(text, encoding="utf-8", newline="\n")
		print("wrote", DOCS_DIR / filename)


if __name__ == "__main__":
	main()
