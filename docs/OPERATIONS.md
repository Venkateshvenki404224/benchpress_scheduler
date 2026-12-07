# Running it in production

- **Proxy and client IP.** Rate limits are counted per client IP, which Frappe reads from the first `X-Forwarded-For`
  value. Your reverse proxy must overwrite `X-Forwarded-For` with the address it saw, not append to what the client
  sent. If it appends, a visitor can forge the header and escape the per-IP limits.
- **Event type limits are ceilings for the whole internet.** Each public event type also has a limit that counts every
  request to it, from everyone, valid or not (per hour: 12000 for the booking page, 6000 for slot lists, 300 for booking
  attempts). It is meant to stop a flood. Reaching it blocks every invitee of that event type until the hour ends, so a
  flood against one link can make it unavailable for a while. Per-IP and per-email limits do the everyday work. Only the
  site config key `scheduler_rl_multiplier` (default 1) scales these numbers.
- **Developer mode off in production.** With `developer_mode` on, Frappe logs every error with its local variables, which
  can include customer data. Keep it off. Demo data always needs `scheduler_allow_demo` in the site's own config (developer mode is not
  enough), and you should remove demo data and that key before real use. Never set `scheduler_allow_local_webhooks`
  in production: with developer mode it lets webhooks reach loopback and private addresses (it is for test sites).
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
