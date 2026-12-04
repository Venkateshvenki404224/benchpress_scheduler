"""Writes the method list of docs/46-api-signatures.md from contract_spec.SPEC and the live stubs.

Run: bench --site scheduler.localhost execute benchpress_scheduler.tests.gen_api_doc.run
Output: <app>/../docs is not mounted in the bench, so the file lands in app/_api_methods.md; move it
into docs/46-api-signatures.md under the hand-written header."""

import importlib
import json
import pathlib

import frappe

from benchpress_scheduler.tests.contract_spec import SPEC

OUT = pathlib.Path(__file__).resolve().parents[2] / "_api_methods.md"
BASE = "/api/method/benchpress_scheduler.api"
WHO = {"guest": "Guest (rate limited)", "HA": "Scheduler Host or Admin", "A": "Scheduler Admin"}


def _short(value, limit=900):
	text = json.dumps(value, ensure_ascii=False)
	return text if len(text) <= limit else text[:limit] + " ... (shortened)"


def _request(module, name, verbs, args):
	path = f"{BASE}.{module}.{name}"
	if "GET" in verbs and "POST" not in verbs:
		qs = "&".join(f"{k}={v}" for k, v in args.items() if not isinstance(v, (dict, list)))
		return f"GET {path}" + (f"?{qs}" if qs else "")
	if "GET" in verbs:
		qs = "&".join(f"{k}={v}" for k, v in args.items())
		return f"GET {path}?{qs}   (POST with a JSON body when reschedule_token is sent)"
	body = json.dumps(args, ensure_ascii=False) if args else "{}"
	return f"POST {path}\nContent-Type: application/json\n\n{body}"


def run():
	lines = []
	current = None
	titles = {
		"public": "api/public.py: guest methods (plan 3.2)",
		"host": "api/host.py: host methods (plan 3.3)",
		"admin": "api/admin.py: admin methods (plan 3.4)",
		"integrations": "api/integrations.py: integration methods (plan 3.5)",
		"oauth": "api/oauth.py: OAuth callbacks (plan 3.5)",
	}
	for module, name, verbs, who, sig, args in SPEC:
		if module != current:
			current = module
			lines += [f"\n## {titles[module]}\n"]
		fn = getattr(importlib.import_module(f"benchpress_scheduler.api.{module}"), name)
		frappe.set_user("Guest" if who == "guest" else "Administrator")
		try:
			result = fn(**args)
			response = _short({"message": result}) if not isinstance(result, type(None)) else "(redirect)"
			if module == "oauth":
				response = "302 redirect to /scheduler/integrations?oauth=failed (stub)"
		except Exception as exc:
			status = getattr(exc, "http_status_code", 500)
			body = {"sched_error": frappe.local.response.get("sched_error"), "exc_type": type(exc).__name__}
			response = f"HTTP {status}\n" + _short(body)
		finally:
			frappe.local.response = frappe._dict()
			frappe.set_user("Administrator")
		lines += [
			f"### `{module}.{name}({sig})`\n",
			f"- Verbs: {', '.join(verbs)}. Who: {WHO[who]}.\n",
			"Request:\n",
			"```http\n" + _request(module, name, verbs, args) + "\n```\n",
			"Response (stub sample, plan shape):\n",
			"```json\n" + response + "\n```\n" if response.startswith("{") else "```\n" + response + "\n```\n",
		]
	OUT.write_text("\n".join(lines))
	print("wrote", OUT, len(SPEC), "methods")
