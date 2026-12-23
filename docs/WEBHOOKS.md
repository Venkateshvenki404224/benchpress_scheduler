# Webhooks

An admin can subscribe a URL to booking events in the host app (Integrations, Webhooks), for Zapier, Make or your own
system. Scope can be the whole workspace, one team or one event type.

Events: `booking.created`, `booking.rescheduled`, `booking.cancelled`. The Send test button posts `booking.test` at once.

Each delivery is an HTTPS `POST` with a JSON body and these headers:

| Header | Value |
|---|---|
| `Benchpress-Signature` | `t=<unix seconds>,v1=<hex HMAC-SHA256>` |
| `Benchpress-Event` | the event type, for example `booking.created` |
| `Benchpress-Delivery` | a stable `evt_...` id, the same on every retry of that delivery |
| `Content-Type` | `application/json` |
| `User-Agent` | `Benchpress-Scheduler-Webhooks/1` |

Example body:

```json
{
  "version": 1,
  "id": "evt_01hxexample",
  "type": "booking.created",
  "created_at": "2026-12-07T05:30:00Z",
  "data": {
    "booking_uid": "bk_example",
    "status": "Confirmed",
    "event_type": {"title": "Intro call (30 min)", "slug": "intro-call", "kind": "One-on-one"},
    "hosts": [{"name": "Tom Becker"}],
    "invitee": {"name": "Asha Demo", "email": "asha.demo@example.com", "time_zone": "Asia/Kolkata"},
    "start_utc": "2026-12-08T05:30:00Z",
    "end_utc": "2026-12-08T06:00:00Z",
    "location": {"type": "Jitsi", "text": ""},
    "video_link": "https://meet.jit.si/example-room",
    "answers": {"company_name": "Demo Co"},
    "previous_start_utc": null,
    "booking_url": "https://your-site.example.com/scheduler/bookings/bk_example"
  }
}
```

`"version": 1` is the version of this payload: [What stays stable](STABILITY.md) says what will not change in it from version
1.0.0, and how a breaking change is announced. New fields may appear; ignore the ones you do not know.

`previous_start_utc` is set on `booking.rescheduled`. The payload never carries a manage token or a reschedule or
cancel link. The body is rebuilt on each attempt, so a retry shows the booking's current state.

### Verify the signature

The signature is `HMAC-SHA256(secret, "<t>." + raw body)`, written in hex. Check it against the raw bytes you received,
before parsing the JSON, compare in constant time, and reject a `t` more than 180 seconds old.

```python
import hashlib
import hmac
import time


def verify(secret: str, raw_body: bytes, header: str, tolerance: int = 180) -> bool:
    parts = {}
    for item in header.split(","):
        key, sep, value = item.strip().partition("=")
        if sep:
            parts.setdefault(key, []).append(value)
    try:
        t = int(parts["t"][0])
    except (KeyError, IndexError, ValueError):
        return False
    if abs(time.time() - t) > tolerance:
        return False
    expected = hmac.new(secret.encode(), f"{t}.".encode() + raw_body, hashlib.sha256).hexdigest().encode()
    # compare bytes: a non-ASCII header value must fail the check, not raise
    return any(hmac.compare_digest(expected, v.encode()) for v in parts.get("v1", []))

# In your handler:  verify(SECRET, request_body_bytes, request.headers["Benchpress-Signature"])
```

A complete receiver using only the standard library is in [`examples/webhook_receiver.py`](../examples/webhook_receiver.py).

### Secret, retries, pausing

- The signing secret is shown once, when you create the subscription or rotate the secret. It is stored in a Password
  field and never returned again. Rotate it from the same screen if you lose it.
- A 2xx answer is success. A 3xx answer (redirects are not followed) and a 4xx answer other than 408, 425 and 429 fail
  at once. A 5xx answer, a 408, 425 or 429, a timeout or a network error is retried after 1 minute, 5 minutes,
  30 minutes, 2 hours, 6 hours and 24 hours, then the delivery is marked Dead. A longer `Retry-After` from the receiver
  is honoured. Timeouts are 5 seconds to connect and 10 seconds to read.
- After 6 failed events in a row the subscription is paused, with the reason shown. Save it again with Active on to resume.
- Targets on loopback, private or link-local addresses (for example `127.0.0.1`, `10.0.0.5`, `169.254.169.254`) are
  refused. A test site can allow loopback and private receivers (and plain `http` to them) by setting **both**
  `developer_mode` and the site config key `scheduler_allow_local_webhooks`; developer mode alone is not enough, because
  it is often on for the whole bench. Never set `scheduler_allow_local_webhooks` in production. Link-local and cloud
  metadata addresses are refused even then.
