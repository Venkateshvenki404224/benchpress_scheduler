# Running it in production

- **Proxy and client IP.** Rate limits are counted per client IP, which Frappe reads from the first `X-Forwarded-For`
  value. Your reverse proxy must overwrite `X-Forwarded-For` with the address it saw, not append to what the client
  sent. If it appends, a visitor can forge the header and escape the per-IP limits.
- **Event type limits are ceilings for the whole internet.** Each public event type also has a limit that counts every
  request to it, from everyone, valid or not (per hour: 12000 for the booking page, 6000 for slot lists, 100 for booking
  attempts). It is meant to stop a flood. Reaching it blocks every invitee of that event type until the hour ends, so a
  flood against one link can make it unavailable for a while. Per-IP and per-email limits do the everyday work. Only the
  site config key `scheduler_rl_multiplier` (default 1) scales these numbers.
- **Booking spam limits.** On top of the per-IP and event type limits, bookings are limited without a third party:
  one email address can book one host or team at most 5 times in 24 hours, and the same email address can try at
  most 5 bookings an hour. The booking page carries a signed form stamp; a booking sent less than 2 seconds after the
  page loaded is refused, and a request without a valid stamp (a script that skips the page) gets a tighter limit of
  10 an hour per IP. One address receives at most 10 booking mails that a guest caused (confirmations, requests,
  reschedules) in 24 hours; after that, those mails are skipped and the job log says why. Host mails are not limited.
  `scheduler_rl_multiplier` scales these numbers too.
- **Optional bot check (Cloudflare Turnstile).** Off by default. To turn it on, create a Turnstile widget for your
  domain in Cloudflare, then as a System Manager open Desk, Scheduler Settings, "Bot check (optional)" and enter the
  site key and the secret key. The booking form then shows the check and every booking is verified with Cloudflare
  before anything is stored. If Cloudflare cannot be reached, bookings are refused until it can (fail closed). Clear
  both keys to turn it off. With it on, the booking page loads a script from `challenges.cloudflare.com`.
- **Security headers.** The app sends `X-Content-Type-Options: nosniff` and a `Referrer-Policy` on every response,
  `Strict-Transport-Security` (one year) when the request came over https, and a frame rule on every page: Frappe's own
  pages can be framed only by this site, the host app and booking pages by nobody, the embed only by **Allowed
  websites**. `/scheduler` and `/book` also get a script policy (`script-src 'self'` plus a per-request nonce). Your
  proxy must pass `X-Forwarded-Proto` for HSTS to be sent; you can also set HSTS at the proxy instead.
- **Hosts are Website Users.** Hosts and Scheduler Admins sign in to `/scheduler` only and are Frappe Website Users,
  so they cannot call Frappe's generic Desk API, see tracebacks, or upload SVG or other script-capable files (photos
  and logos are PNG, JPG or GIF). Give someone System Manager only if they need Desk. After updating, run
  `bench --site your-site.example.com migrate` so existing hosts are moved.
- **Developer mode off in production.** With `developer_mode` on, Frappe logs every error with its local variables, which
  can include customer data. Keep it off. Demo data always needs `scheduler_allow_demo` in the site's own config (developer mode is not
  enough), and you should remove demo data and that key before real use. Never set `scheduler_allow_local_webhooks`
  in production: with developer mode it lets webhooks reach loopback and private addresses (it is for test sites).
- **Outgoing mail.** Set up a default outgoing Email Account (Desk, Email Account, "Default Outgoing"). Without it,
  confirmations and reminders cannot be sent, and the host dashboard shows a warning. Mail of bookings that are still
  to come is sent as soon as an outgoing account is saved (or within a minute), so nobody has to press Retry.
- **Mail status.** A booking mail is handed to Frappe's Email Queue and shows as **Sending** in the integration log
  until Frappe has sent it; then it is **Sent**. If the mail server refuses it after Frappe's retries, the mail is
  **Failed** with the server's answer, the dashboard warns the admin (and the host of that booking), and the Health
  panel on Integrations counts it (`mail_failed_7d`). An admin can press Retry in the integration log; a mail for a booking that was
  cancelled since is skipped, never sent late. `mail_waiting` counts mail still not sent after an hour: check the
  scheduler and the mail server.
- **Background workers and scheduler.** Mail, webhooks, calendar writes, reminders and expiry of pending requests run as
  background jobs. Run at least 2 `bench worker` processes (set `background_workers` in `common_site_config.json`),
  because a job holds its worker while it waits for a slow provider. Keep the scheduler enabled
  (`bench --site your-site.example.com enable-scheduler`) and set `scheduler_tick_interval` to `60` in
  `common_site_config.json`. With the scheduler off, no reminder is sent, unanswered requests never expire (their
  times stay held), meetings are never marked Completed and lost jobs are not picked up again; the admins' dashboard
  then says "Background jobs are off", and so does the Health panel on Integrations (`scheduler_enabled: false` in
  `admin.get_health`).
- **A host's calendar connection breaks.** When Google or Zoho stops accepting a host's connection (the host changed
  their password or removed access, an admin policy, a long idle time, or new client keys), the app cannot read that
  host's busy times or add new bookings to their calendar. **Decision: booking links stay open.** Slots are then
  worked out from the host's weekly hours and their bookings in the app only, so an invitee may pick a time when the
  host's calendar is busy. Closing every link instead would turn one expired token into lost bookings with no
  warning to the invitee. To keep the gap short: the host gets one email ("Connect your Google account again") with a
  link to Integrations, their dashboard shows "Connect your Google account again", every admin's dashboard
  lists the hosts concerned, and the Health panel on Integrations has them (`calendars_to_reconnect`). When the host connects again,
  the bookings that could not be written to their calendar meanwhile are added (confirmed bookings still to come).
- **Time.** Stored times are UTC. Slots are computed in the host's zone with the IANA time zone database, so daylight
  saving changes are handled, and the booking page shows the invitee's zone and lets them change it.
- **Secrets.** Client secrets, tokens and webhook secrets are kept in Password fields. Do not put them in site config
  files or commit them.
- **Manage links in stored mail.** The invitee's mail carries the secret reschedule and cancel link. Frappe keeps a
  copy of every queued mail in Email Queue for weeks; the app removes the token from that copy of a booking mail
  within 5 minutes of it being sent (the scheduler must be enabled). A mail that failed keeps its link for 3 days, so
  a System Manager can still retry it from Desk, then loses it too. Mails not sent yet keep the link until they go out.
- **Backups.** Back up the site as usual (`bench backup`). Booking, connection and log data live in the site database.
