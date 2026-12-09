# Changelog

All notable changes to Benchpress Scheduler are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- **Reports, "This month":** now the whole calendar month, the days still to come included, compared with the whole
  previous month. Before, it ran to today, so a meeting booked for later this month showed as 0 in Reports while the
  Bookings list showed it. Meetings held and no-shows still only count meetings that have ended.
- **Settings for an admin without a host profile:** instead of the red error "You do not have a host profile yet. Ask
  an admin to invite you as a host." with a Try again that could never work, a note says why there is nothing to set,
  with **Open People**. A workspace admin (not the built-in Administrator) also gets **Make me a host**
  (`admin.make_me_host`), which adds their host profile and the Scheduler Host role.

- **Booking emails are sent at once.** Confirmations, requests, reschedules, cancellations and reminders used to wait
  in Frappe's Email Queue for its next flush (every 4 minutes by default), so they arrived up to about 4 minutes after
  the booking. They are now sent as soon as their background job ends, and the Activity log reads **Sent** right away.
  A mail the server does not take at once stays in the queue and is retried in the background as before. The
  "Connect your account again" email is sent at once too. No setting to change.

### Added

- **Integrations, Google and Zoho keys (Benchpress staff):** setup links above the key form. Google: turn on the
  Calendar and Gmail APIs, the OAuth consent screen, and create the OAuth client in Google Cloud. Zoho: the Zoho API
  Console of the chosen data centre (.com, .in or .eu). Both link to the setup guide (docs/INTEGRATIONS.md). Each
  opens in a new tab.

### Fixed

- **Stored booking mail kept the manage link (Frappe 16.55):** the 5-minute step that removes the invitee's
  reschedule and cancel link from sent mail kept in the Email Queue imported a Frappe helper that 16.55 removed, and
  failed on every run, so those copies kept a working link. It now uses the standard library, and the next run
  cleans the copies it missed.
- **Dashboard, first sign-in as an admin:** an admin with no host profile (for example the site's Administrator)
  saw no **Get ready in four steps** list and no word why. They now get a note, "You do not take bookings with this
  account", with **Open People** to invite the hosts (or themselves), and **Dismiss**.
- **Dashboard and Health, "Email is not set up":** the warning no longer says "until an admin adds" an account, which a
  workspace admin cannot do in the app. A workspace admin now reads "Write to your Benchpress contact"; Benchpress
  staff (System Manager) get an **Add email account** button that opens Desk's new Email Account form.

## [0.2.1] - 2026-12-08

Small fixes found while writing the user guide. No migration step: update the app and restart.

### Fixed

- **Health, "Links in emails":** a workspace admin now reads plain words ("Links in emails point to {address}. Ask your
  Benchpress contact to set the site's web address.") instead of a setting name and a server command. Benchpress
  staff (System Manager) still see the setting name and the command.
- **Health and Dashboard, background jobs:** when background jobs are switched on but paused (for example during an
  update), they now say "Background jobs are paused" instead of "Background jobs are running". Switched off still
  says "Background jobs are off".
- **Event types:** the switch on each card now reads **Off** when the event type is off, and **On** when it is on.
  Before, it always read "On".
- **Activity log:** the log page is now called **Activity log**, like the buttons that open it. It was titled
  "Integration log".

## [0.2.0] - 2026-12-07

A production readiness release: security, reliability and performance work after a full audit, a licence change, and
documentation for the people who use and run the app. Read the upgrade notes before you update.

### Upgrade notes

- **Back up first, then migrate.** `bench update --apps benchpress_scheduler`, or `bench get-app ... --overwrite`
  followed by `bench --site your-site migrate`, then `bench restart`. No build step is needed. The steps are in
  [Running in production](docs/OPERATIONS.md#upgrading).
- **Migrate runs three patches.** Hosts and Scheduler Admins become Frappe *Website Users* (they never used Desk;
  a user who also has System Manager stays a System User). Old time zone names stored on hosts, schedules and
  bookings are renamed to the current ones (Asia/Calcutta becomes Asia/Kolkata). New database indexes are added
  and each booking's start is copied onto its host rows. All three are safe to run more than once.
- **Zoho: reconnect once.** The app now asks Zoho only for the operations it uses. A connection made before this
  release keeps its wider permission until someone presses **Connect Zoho** again.
- **Embedding: list your websites.** With **Allowed websites** (Workspace) empty, no other site can show a
  booking page in a frame; before, any site could. Add each website that embeds your booking pages before you
  update, or the embed shows nothing there.
- **Set `host_name`.** Emails are written by background jobs, so links in them use the site config's `host_name`.
  Without it they start with `http://<site name>`. Run
  `bench --site your-site set-config host_name https://book.example.com`. The Health panel now warns when it is
  missing.
- **Google and Zoho client keys** can be seen and saved only by a System Manager. A Scheduler Admin still connects
  accounts once the keys are in place.
- **Photos and logos** must be PNG, JPG or GIF (SVG, WebP and ICO uploads are refused for Website Users).
- **Webhooks to http or local addresses** now need developer mode *and* the site flag
  `scheduler_allow_local_webhooks` (test sites only). Production webhooks must be https, as before.
- **Demo data** needs `scheduler_allow_demo` in the site's own config; developer mode alone no longer allows it.

### Security

- Only System Managers see and save the Google and Zoho client keys and redirect addresses.
- Hosts and Scheduler Admins are Website Users: no generic Desk API, no error tracebacks, no script-capable uploads.
- Only an admin changes who is in a team and who manages it; a team manager edits the team's details and event
  types.
- Booking spam limits without a third party: a signed form stamp with a minimum fill time, 5 bookings a day per
  email and host or team, a tighter limit for requests that skip the page, and at most 10 booking emails a day to
  one address. An optional Cloudflare Turnstile check can be turned on in Scheduler Settings.
- Booking a group session with an email that already holds a seat gives the same answer as a new booking, so the
  page cannot be used to find out who is registered.
- The secret reschedule and cancel link is removed from the stored copy of every sent booking email.
- Security headers on every response, a script policy with a per-request nonce on the app and booking pages, and
  HSTS over https. Booking pages can be framed only by the websites you list.
- The embed talks only to the page that frames it, never to every window.
- Zoho permissions are narrowed to the operations the app uses; no CRM delete.
- Guest names and other stored plain text lose every angle bracket, not only whole tags.
- Demo load and reset are for System Managers on a site flagged for demo data, and a failed load puts the mail
  settings back.

### Reliability

- Emails, calendar writes and CRM records check the booking when they run: a late or retried job never confirms a
  meeting that was cancelled meanwhile.
- A booking email shows **Sending** until the mail server has taken it, then **Sent**; a refused email is
  **Failed** with the server's answer. Email that could not go out because no account was set up is sent once one
  is saved.
- Two jobs of one booking that run at the same moment make one calendar event and one CRM record.
- When a host's Google or Zoho connection breaks, the host gets one email, their dashboard and the admins'
  dashboards say so, and bookings missed meanwhile are written to the calendar after they reconnect.
- The dashboard warns about undelivered booking emails and, for admins, a stopped scheduler. Admins get a
  **Health** panel on Integrations: email, background jobs, booking emails, calendar connections and the address
  used in emailed links.
- A host whose user account is disabled takes no bookings. Switching a host or an event type off keeps its
  upcoming bookings, and invitees can still reschedule or cancel them; the app asks before switching off.
- The only schedule of a host cannot be deleted while an active event type uses it.
- A request moved to a new time before the host answered sends a "request moved" email, with no calendar invite
  until it is accepted. Reminders that fell due while a request waited are not sent late.
- The daily clean-up of old activity log rows works through any backlog instead of 1,000 rows a day.
- Expiry of unanswered requests and completion of finished meetings work through a backlog in batches, so they
  catch up after the scheduler was off.
- Bookings work with MariaDB's snapshot isolation on (the 11.8 default).

### Performance

- New database indexes for the Bookings tabs and counts, the dashboard, and the background scans. At 50,000
  bookings the Upcoming tab went from 62 ms to 14 ms and the admin dashboard from 106 ms to 55 ms.
- The slot engine reads only a host's bookings around the month shown, not every booking they ever had.
- Expiring a request takes about 45% fewer database statements, and marking a meeting completed about 70% fewer.
- Report results are kept for 60 seconds per user and filters, and dropped as soon as any booking changes.
- The booking page asks for its details and its times at the same moment and loads the time zone search and
  dropdown questions only when they are used: about 19 KB less JavaScript (gzip) and times on screen half a second
  sooner on a slow phone connection.
- The time zone list is read once per process instead of on every booking.

### Changed

- **Licence: GNU AGPL-3.0** (was MIT). If you run a modified version on a server that others use, the AGPL asks
  you to offer them its source code.
- The workspace time zone of a new install is the site's time zone, or Asia/Kolkata when the site has none (it
  was left empty).
- Uninstalling the app also removes its two roles and its scheduled jobs.
- Demo commands on a site that does not allow demo data answer with one clear line instead of a traceback.
- Wording across the host app: "email" for booking emails, plain names for the dashboard warnings, and the
  Integrations cards no longer show developer settings to a client's admin.

### Documentation

- A user guide with annotated screenshots for admins, hosts, team managers and customers, on the
  [project wiki](https://github.com/Venkateshvenki404224/benchpress_scheduler/wiki).
- [Running in production](docs/OPERATIONS.md): a production checklist, monitoring, backups (including the
  encryption key), upgrading and uninstalling.
- The README is split into reference pages: integrations, webhooks, embedding, development and demo data.
- Installing no longer says to finish Frappe's setup wizard: the app does not need it.

### Continuous integration

- Every push and pull request runs lint, the frontend unit tests and the full server test suite on a fresh
  Frappe v16 site.

## [0.1.0] - 2026-12-04

First public release.

- Host app at `/scheduler`: dashboard, event types (one-on-one, round robin, collective, group seats), availability
  with date overrides, bookings, Reports with CSV export, teams, people, branding with light and dark themes.
- Public booking pages at `/book` with add-to-calendar, a manage link, and inline, pop-up and floating embeds.
- Integrations: Google Calendar, Meet and Gmail; Zoho CRM, Calendar and Meeting; Jitsi; signed webhooks; an
  activity log.

[0.2.1]: https://github.com/Venkateshvenki404224/benchpress_scheduler/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/Venkateshvenki404224/benchpress_scheduler/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Venkateshvenki404224/benchpress_scheduler/releases/tag/v0.1.0
