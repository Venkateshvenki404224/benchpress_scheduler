<div align="center" markdown="1">

<a href="https://github.com/Venkateshvenki404224/benchpress_scheduler">
    <img src=".github/logo.svg" height="96" alt="Benchpress Scheduler logo">
</a>

<h1>Benchpress Scheduler</h1>

**Booking links your team and your customers will actually use. On your own Frappe site.**

[![Release](https://img.shields.io/github/v/release/Venkateshvenki404224/benchpress_scheduler?color=0F8C80)](https://github.com/Venkateshvenki404224/benchpress_scheduler/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-F6B83E)](LICENSE)
[![Frappe v16](https://img.shields.io/badge/Frappe-v16-0089FF)](https://github.com/frappe/frappe/tree/version-16)
[![Python 3.14](https://img.shields.io/badge/python-3.14-3776AB)](https://www.python.org/)
[![UI: Vue + Reka UI](https://img.shields.io/badge/UI-Vue%20%2B%20Reka%20UI-0F8C80)](#under-the-hood)

<div>
    <img width="1400" alt="Benchpress Scheduler: the host dashboard on a laptop and the booking page on a phone" src=".github/screenshots/hero.png">
</div>

[Key Features](#key-features) - [User guide](https://github.com/Venkateshvenki404224/benchpress_scheduler/wiki) - [Install](#getting-started-production) - [Roles](#roles) - [Try it with demo data](#demo-data) - [Integrations](#integrations)

</div>

## Benchpress Scheduler

Benchpress Scheduler is a self-hosted booking product built on Frappe, in the spirit of Calendly and Nylas Scheduler. A host or a team publishes event types (a 30 minute intro call, a support call answered by the next free person, a webinar with ten seats), sets their weekly hours, and shares a link. The invitee picks a time on a clean public page with no account, and gets a confirmation with a calendar invite, a video link, and links to reschedule or cancel.

It is for small companies, agencies, consultants and support or sales teams who want the booking page, the reminders and the numbers on their own site, under their own brand, with their own data. Hosts and invitees never see Frappe's Desk: the host app lives at `/scheduler` and the booking pages at `/book`.

### Motivation

Booking tools are easy to start and awkward to own. The data sits with a vendor, the brand is theirs, every seat costs money, and connecting your CRM means yet another plan. If you already run Frappe, the pieces are there: users, roles, email, background jobs. Benchpress Scheduler puts a proper booking product on top of them, so a booking, its history and its numbers live next to the rest of your business data.

### Key Features

-   **One-click booking links:** every event type has its own link with a Copy button. Links can be prefilled with the invitee's name and email, and every event type has a live preview of what invitees will see.
-   **Built for teams:** round robin (the next free person, by priority and weight, with the rule written out in plain words), collective meetings where several hosts join one call, and group sessions with a seat count and "seats left". A team manager sees their team's bookings and counts per host.
-   **Make it yours:** your name, logo (light and dark), colours and email footer, applied to the app and to every booking page. Light and dark themes. The booking pages are served from your own site's domain, or embed them on your website.
-   **Meet anywhere:** Jitsi, Google Meet, Zoho Meeting, your own link, phone or in person. Jitsi and custom links work with no keys.
-   **Work smarter:** email reminders, signed webhooks with retries and a log, Zoho CRM leads, contacts and accounts, and a Reports page with bookings over time, by event type, by host and busiest times, with CSV export and no-show marking.
-   **Book anywhere:** share a link, or embed the page inline, as a popup, or as a floating button on your own website. The host app installs as a desktop or phone app. System Managers also see it as a tile on the Frappe apps screen; everyone else is sent straight to `/scheduler`.

    <details>
    <summary>Screenshots</summary>

    <div>
        <img width="1400" alt="The host dashboard" src=".github/screenshots/dashboard.png">
    </div>
    <div>
        <img width="1400" alt="Event types, team tab" src=".github/screenshots/event-types.png">
    </div>
    <div>
        <img width="1400" alt="The event type editor with a live preview" src=".github/screenshots/event-type-editor.png">
    </div>
    <div>
        <img width="1400" alt="Weekly availability" src=".github/screenshots/availability.png">
    </div>
    <div>
        <img width="1400" alt="Bookings with the booking drawer" src=".github/screenshots/bookings.png">
    </div>
    <div>
        <img width="1400" alt="Reports: bookings, no-shows, by event type and host" src=".github/screenshots/reports.png">
    </div>
    <div>
        <img width="1400" alt="A team with its members and round robin counts" src=".github/screenshots/teams.png">
    </div>
    <div>
        <img width="1400" alt="Branding with a live preview" src=".github/screenshots/branding.png">
    </div>
    <div>
        <img width="1400" alt="Integrations, honestly marked Not configured" src=".github/screenshots/integrations.png">
    </div>
    <div>
        <img width="1400" alt="The public booking page" src=".github/screenshots/booking-page.png">
    </div>
    <div>
        <img width="1400" alt="The booking page embedded inline on a customer website" src=".github/screenshots/embed.png">
    </div>
    <div>
        <img width="1100" alt="The user menu with Install app" src=".github/screenshots/install.png">
    </div>
    <div>
        <img width="390" alt="The booking page on a phone" src=".github/screenshots/booking-page-phone.png">
        <img width="390" alt="The confirmation on a phone" src=".github/screenshots/confirmation-phone.png">
    </div>

    </details>

> [!NOTE]
> Google (Calendar, Meet, Gmail sending) and Zoho (Calendar, Meeting, CRM) are built and tested against recorded API answers and a mock server. They have **not yet been verified with a live Google or Zoho account**. Until you add your own keys the Google and Zoho cards say "Not configured". The setup guide, the redirect addresses and what is still unconfirmed are in [`docs/INTEGRATIONS.md`](docs/INTEGRATIONS.md).

All screenshots show the invented demo data (see [Demo data](#demo-data)).

### Roles

| Role | Can do |
|---|---|
| **Scheduler Admin** | Everything a host can, plus Branding, Workspace settings (time zone, consent text, embed addresses), People (invite and switch off hosts), creating teams, the Google and Zoho keys, webhooks and the activity log, and every event type, booking and report on the site |
| **Scheduler Host** | Their own profile, weekly hours and date overrides, event types, the bookings they host and their reports; connects their own calendar and mailbox. Sees (read only) the event types and per-host counts of teams they belong to |
| **Team manager** | A host marked as manager of a team: also edits the team and its event types, and sees the team's bookings and reports |
| **Invitee** | Needs no login. Books, reschedules and cancels from the page and from secret links in their email |

A host needs a host profile as well as the role: inviting someone from **People** creates both. System Managers keep Desk. Nobody else is sent there.

### Under the Hood

-   [Frappe Framework](https://github.com/frappe/frappe) v16 for users, roles, permissions, email and background jobs. No ERPNext needed.
-   **Vue 3 with frappe-ui and Reka UI.** Reka UI is headless, so behaviour and accessibility come from it and the look is the app's own Tailwind styling. The built frontend is part of the repository, so installing needs no build step. No CDN scripts.
-   **Two shells:** the host app at `/scheduler` and the public pages at `/book`. The embed route can only be framed by the sites you list; everything else refuses to be framed.
-   **Time is UTC in the database;** slots are computed in the host's zone with the IANA database, so daylight saving is handled. Double bookings are prevented with locks and a database backstop.
-   **Private by default:** secrets live in Password fields, webhooks are signed, rate limits guard every public method, and the app loads no scripts from outside.
-   **Tests:** the Python suite (`benchpress_scheduler/tests`) covers the engine, API, permissions, integrations and demo loader, and Vitest covers frontend units. The browser end-to-end specs (Playwright: host app, guest pages, phone widths, embed, the full demo story) are kept outside this repository.

### Compatibility

| Benchpress Scheduler | Frappe | Python | MariaDB | Node (build only) |
| :-- | :-- | :-- | :-- | :-- |
| `main` | version-16 | 3.14 | 11.8 | 24 |

## Getting Started (Production)

The app is public at https://github.com/Venkateshvenki404224/benchpress_scheduler.

### Any Frappe v16 bench

1. Finish Frappe's setup wizard on the site first (language, country, time zone, currency and the first user). Until it is done Frappe sends users to the wizard.
2. Get the app and install it:

    ```bash
    bench get-app https://github.com/Venkateshvenki404224/benchpress_scheduler --branch main
    bench --site your-site.example.com install-app benchpress_scheduler
    bench --site your-site.example.com migrate
    ```

3. As a System Manager, give the first admin the **Scheduler Admin** role in Desk (User, Roles). They sign in at `/login` and land on `/scheduler`.
4. The admin invites hosts from **People**. This creates the user with the **Scheduler Host** role and their host profile, and sends Frappe's welcome mail once outgoing mail is set up. Giving the role by hand is not enough: a host also needs a host profile, and People creates it. People cannot invite an address that already has a user; for such a user (for example an admin who also takes bookings) a System Manager adds a **Scheduler Host** record for that user in Desk.
5. As an admin, open **Workspace** to set the default time zone, week start, consent text and the sites allowed to embed your pages, and **Branding** to make it yours.
6. Read [Operations](#operations) before you go live: a default outgoing Email Account, at least two workers, the scheduler on.

`install-app` creates the two roles, the settings with sensible defaults, the default branding and the database indexes, and Frappe syncs the Desk workspace for System Managers. The email templates ship as files with the app. There is nothing to set up by hand, and `bench migrate` keeps it in step on later updates. The built frontend ships in `benchpress_scheduler/public/frontend` and `benchpress_scheduler/www`, so no `yarn build` is needed.

To remove the app: `bench --site your-site.example.com uninstall-app benchpress_scheduler` (this deletes its bookings, so back up first).

## Getting Started (Development)

1. [Set up a bench](https://docs.frappe.io/framework/user/en/installation) on the `version-16` branch and run `bench start`.
2. In a new terminal, from the `frappe-bench` folder:

    ```sh
    bench get-app https://github.com/Venkateshvenki404224/benchpress_scheduler --branch main
    bench new-site scheduler.localhost --install-app benchpress_scheduler
    bench --site scheduler.localhost set-config developer_mode 1
    ```

    Then open `http://scheduler.localhost:8000`, sign in as Administrator, finish the setup wizard, and go to `/scheduler`.

3. Change the frontend: in `apps/benchpress_scheduler/frontend` run `yarn` once, then `yarn build` after each change. It rebuilds `benchpress_scheduler/public/frontend`, `www/scheduler.html` (the host shell) and `www/book.html` (the guest shell). Commit the build output. The Vite dev server (`yarn dev`) is not wired to Frappe in this setup (no API proxy), so check changes through the bench at port 8000.
4. Run the tests on a test site, not on a site with real bookings:

    ```sh
    bench --site scheduler.localhost set-config allow_tests true
    bench --site scheduler.localhost run-tests --app benchpress_scheduler
    ```

    Frontend unit tests: `yarn test` in `frontend`.

## Demo data

Demo data is invented and obviously fake: "Demo Co", `demo.host1@example.com` and similar. It exists to show the product and is off by default. It loads only when the site has `developer_mode` on, or the site config key `scheduler_allow_demo` is set. Otherwise loading and removing refuse to run.

> [!WARNING]
> Load demo data only on a demo or test site. Loading, resetting and removing it also clear the Google and Zoho client keys and switch off Frappe's Google Settings. Loading turns on `mute_emails` for the whole site and adds a "Demo outbox" Email Account as the default outgoing account.

Load it (safe to repeat: it replaces the demo rows and never makes a second set). The password for the demo users comes from an environment variable. It is never printed or written to a file; Frappe keeps only the usual password hash:

```bash
export SCHED_DEMO_PASSWORD='choose-a-password'
bench --site your-site.example.com set-config scheduler_allow_demo 1     # if developer_mode is off
bench --site your-site.example.com execute benchpress_scheduler.demo.load.run
```

This creates four demo users (`demo.admin`, `demo.host1`, `demo.host2`, `demo.host3`, all at `example.com`), one team (`demo-sales`), five event types, four schedules, a handful of upcoming bookings (a pending request, a webinar with three seats) and **about 70 invented past bookings over the last 90 days** so Reports has something to show: weekdays at realistic hours, a gentle upward trend, about 10 percent cancelled with a reason, about 6 percent marked as no-shows, and webinar sessions with several seats. The history follows the same pattern on every load, dated back from the day you load it. The load also adds a webhook subscription to `http://127.0.0.1:8099/hook` (its secret is written to `/tmp/sched-demo-webhook.secret` on the bench machine) and the "Demo outbox" email account, and turns on `mute_emails` and `scheduler_demo_mode` in that site's config, so no mail leaves the site and no mail, webhook or CRM job is queued by the load.

Booking links after loading (use your own host name):

| Link | What it is |
|---|---|
| `/book/h/demo-host1/intro-call` | one-on-one |
| `/book/t/demo-sales/support-call` | team, round robin |
| `/book/t/demo-sales/team-interview` | team, collective |
| `/book/h/demo-host1/product-webinar` | group event with seats |
| `/book/h/demo-host2/strategy-consult` | one-on-one, host confirms each request |

Reset to the starting state (rebuilds the demo bookings relative to today): sign in as `demo.admin`, open **Workspace**, and press Reset in the demo panel. From the command line:

```bash
bench --site your-site.example.com execute benchpress_scheduler.demo.load.reset
```

Remove demo data completely (the demo rows including the past history, the demo users, the "Demo outbox" account, the two site-config keys `mute_emails` and `scheduler_demo_mode`, and the webhook secret file; no demo `@example.com` row is left). It refuses to run inside a web request, so it is command line only:

```bash
bench --site your-site.example.com execute benchpress_scheduler.demo.load.remove
```

Everything the loader makes carries `is_demo = 1`. Your own event types, hosts and bookings are not touched, except that load, reset and remove also delete any booking whose invitee matches `demo.%@example.com` or that has a demo host, any event type owned by a demo host or team and its bookings, the jobs of those bookings, and the demo users' calendar connections. The Google and Zoho keys are cleared as described in the warning above.

## Integrations

| Integration | Needs keys | Status |
|---|---|---|
| Jitsi, custom link, phone, in person | no | works |
| Signed webhooks | no | works, with retries and a log |
| Google Calendar, Meet, Gmail sending | your Google client | built and tested on recorded answers, not yet verified live |
| Zoho Calendar, Meeting, CRM (Lead, Contact, or Contact and Account) | your Zoho client | built and tested on recorded answers, not yet verified live |

An admin saves the client id and secret once per workspace (Integrations page), then each host presses Connect on their own card. Step by step, with the redirect addresses and scopes to register: [`docs/INTEGRATIONS.md`](docs/INTEGRATIONS.md).

## Using it

### Webhooks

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
    "hosts": [{"name": "Demo Host One"}],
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

`previous_start_utc` is set on `booking.rescheduled`. The payload never carries a manage token or a reschedule or
cancel link. The body is rebuilt on each attempt, so a retry shows the booking's current state.

#### Verify the signature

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

A complete receiver using only the standard library is in [`examples/webhook_receiver.py`](examples/webhook_receiver.py).

#### Secret, retries, pausing

- The signing secret is shown once, when you create the subscription or rotate the secret. It is stored in a Password
  field and never returned again. Rotate it from the same screen if you lose it.
- A 2xx answer is success. A 3xx answer (redirects are not followed) and a 4xx answer other than 408, 425 and 429 fail
  at once. A 5xx answer, a 408, 425 or 429, a timeout or a network error is retried after 1 minute, 5 minutes,
  30 minutes, 2 hours, 6 hours and 24 hours, then the delivery is marked Dead. A longer `Retry-After` from the receiver
  is honoured. Timeouts are 5 seconds to connect and 10 seconds to read.
- After 6 failed events in a row the subscription is paused, with the reason shown. Save it again with Active on to resume.
- Targets on private or link-local addresses (for example `169.254.169.254`) are refused. Plain `http` is accepted only
  when `developer_mode` is on and the address is loopback or private.

### Embed a booking page

Paste this where the booking page should appear, with your own site and the event type's path. The Share tab of every
event type shows the exact snippet with a Copy button.

```html
<div data-benchpress-inline data-url="https://your-site.example.com/book/e/h/demo-host1/intro-call"></div>
<script async src="https://your-site.example.com/assets/benchpress_scheduler/embed.js"></script>
```

Optional attributes on the `div`: `data-name` and `data-email` to prefill the form, and `data-utm-source` (any
`data-utm-*`) to carry campaign tags. The script has no dependencies, adds an iframe and resizes it to fit.

The embed route is `/book/e/...`. It may be framed only by the sites listed under Embed addresses in the Workspace
page (one origin per line, for example `https://www.example.com`). An empty list lets any site frame it. Every other page
of the app, including the host app and the manage page, refuses to be framed.

### Operations

- **Proxy and client IP.** Rate limits are counted per client IP, which Frappe reads from the first `X-Forwarded-For`
  value. Your reverse proxy must overwrite `X-Forwarded-For` with the address it saw, not append to what the client
  sent. If it appends, a visitor can forge the header and escape the per-IP limits.
- **Event type limits are ceilings for the whole internet.** Each public event type also has a limit that counts every
  request to it, from everyone, valid or not (per hour: 12000 for the booking page, 6000 for slot lists, 300 for booking
  attempts). It is meant to stop a flood. Reaching it blocks every invitee of that event type until the hour ends, so a
  flood against one link can make it unavailable for a while. Per-IP and per-email limits do the everyday work. Only the
  site config key `scheduler_rl_multiplier` (default 1) scales these numbers.
- **Developer mode off in production.** With `developer_mode` on, Frappe logs every error with its local variables, which
  can include customer data. Keep it off. Demo data then needs `scheduler_allow_demo`, and you should remove demo data
  before real use.
- **Outgoing mail.** Set up a default outgoing Email Account (Desk, Email Account, "Default Outgoing"). Without it,
  confirmations and reminders cannot be sent, and the host dashboard shows a warning.
- **Background workers and scheduler.** Mail, webhooks, calendar writes, reminders and expiry of pending requests run as
  background jobs. Run at least 2 `bench worker` processes (set `background_workers` in `common_site_config.json`),
  because a job holds its worker while it waits for a slow provider. Keep the scheduler enabled
  (`bench --site your-site.example.com enable-scheduler`) and set `scheduler_tick_interval` to `60` in
  `common_site_config.json`.
- **Time.** Stored times are UTC. Slots are computed in the host's zone with the IANA time zone database, so daylight
  saving changes are handled, and the booking page shows the invitee's zone and lets them change it.
- **Secrets.** Client secrets, tokens and webhook secrets are kept in Password fields. Do not put them in site config
  files or commit them.
- **Backups.** Back up the site as usual (`bench backup`). Booking, connection and log data live in the site database.

## License

[MIT](LICENSE). Built on the [Frappe Framework](https://github.com/frappe/frappe). Published by Benchpress.

<br>
<br>
<div align="center" style="padding-top: 0.75rem;">
    <picture>
        <source media="(prefers-color-scheme: dark)" srcset=".github/benchpress-dark.png">
        <img src=".github/benchpress-light.png" alt="Benchpress" height="32"/>
    </picture>
</div>
