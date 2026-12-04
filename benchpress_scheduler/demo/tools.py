"""QA helper functions, run through `benchl --site <site> execute ...`.

Not whitelisted: these are callable only from the bench CLI, never over HTTP.
"""
import json

import frappe


# Counter key prefixes (all stored under this site's `<db_name>|` namespace):
#   rl:...                 frappe.rate_limiter decorator counters
#   rate-limit-counter-... site-config rate limit
#   sched_rl:...           the app's own per-email / per-token counters (plan 3.2); if the
#                          app picks another prefix, add it here.
RATE_LIMIT_PREFIXES = ("rl:", "rate-limit-counter-", "sched_rl:")


def reset_rate_limits(quiet=False):
    """Delete this site's rate-limit counters only.

    frappe.cache.get_keys() builds `<db_name>|<prefix>*`, so only the current site's
    counters match; other sites on the shared bench and all non-limiter keys stay.
    """
    n = 0
    for prefix in RATE_LIMIT_PREFIXES:
        keys = frappe.cache.get_keys(prefix)
        n += len(keys)
        frappe.cache.delete_value(list(keys), make_keys=False)
    if not quiet:
        print(f"cleared {n} rate-limit counters on {frappe.local.site}")
    return n


def newest_email_eml(recipient):
    """Print the newest Email Queue message for `recipient` as JSON between markers."""
    rows = frappe.get_all(
        "Email Queue Recipient",
        filters={"recipient": recipient},
        fields=["parent"],
        order_by="creation desc",
        limit=1,
    )
    if not rows:
        return None
    # newest queue entry holding that recipient
    queue = frappe.get_all(
        "Email Queue",
        filters={"name": ["in", [r.parent for r in rows]]},
        fields=["name", "message"],
        limit=1,
    )
    if not queue or not queue[0].message:
        return None
    print("<<EML>>" + json.dumps(queue[0].message) + "<<END>>")
    return queue[0].name


def find_text(pattern: str = "%@example.com%") -> dict:
    """Count rows of the app's doctypes (and its two single doctypes) whose text fields match `pattern`.

    Used by the G2 check: after `demo.load.remove` the answer is {}.
    """
    text_types = ("Data", "Small Text", "Text", "Long Text", "JSON", "Link", "Dynamic Link", "Text Editor", "Code")
    hits = {}
    for dt in frappe.get_all("DocType", filters={"module": "Benchpress Scheduler"}, pluck="name"):
        meta = frappe.get_meta(dt)
        fields = [f.fieldname for f in meta.fields if f.fieldtype in text_types]
        if not fields:
            continue
        if meta.issingle:
            n = frappe.db.sql(
                "select count(*) from `tabSingles` where doctype=%s and `field` in %s and `value` like %s",
                (dt, fields, pattern),
            )[0][0]
        else:
            n = 0
            for f in fields:
                n += frappe.db.count(dt, {f: ("like", pattern)})
        if n:
            hits[dt] = n
    return hits
