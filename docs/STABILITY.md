# What stays stable

This applies from version 1.0.0. Before that, anything may change, and the changelog says what did.

**Covered**
- The methods listed as stable in the [API reference](API.md): their names, HTTP methods, parameters, who may call them, their `sched_error` codes and HTTP statuses, and the response keys the reference lists, including the nested ones its notes name.
- Webhooks with `"version": 1`: the event types, the listed body fields and their meaning, the `Benchpress-*` headers and how the signature is computed.

**Not covered**
- Methods listed as internal or not listed, and parameters not in the reference.
- Error message text, rate limit numbers, retry timings, and the order of keys.
- DocType fields read or written through Frappe REST. The changelog notes changes to the documented doctypes.
- Frappe's own API behaviour.

**Allowed in any release:** a new method, a new optional parameter, a new response key, a new webhook field or event type, a new error code for a new situation. Clients must ignore what they do not know.

**Breaking:** removing or renaming anything covered, making a parameter required, changing the type or meaning of a covered parameter, response key or webhook field, or allowing fewer people to call a method.

**How a breaking change is announced**
1. A minor release lists it under "Deprecated" in the changelog, with the replacement and the version that removes it. The API reference marks it deprecated.
2. The old behaviour keeps working for at least 90 days and until the next major version.
3. The major release lists it under "Removed" or "Changed" with the steps to upgrade.
4. A breaking webhook change is a new payload version. Version 1 keeps being sent until the major release that removes it.

**Security exception:** a fix for a security problem may break this rule in any release. The changelog says so.
