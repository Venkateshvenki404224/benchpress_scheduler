# Demo data

Demo data is invented and obviously fake: "Demo Co", `demo.host1@example.com` and similar. It exists to show the product and is off by default. It loads only when the site has `developer_mode` on, or the site config key `scheduler_allow_demo` is set. Otherwise loading and removing refuse to run.

> [!WARNING]
> Load demo data only on a demo or test site. Loading, resetting and removing it also clear the Google and Zoho client keys and switch off Frappe's Google Settings. Loading turns on `mute_emails` for the whole site and adds a "Demo outbox" Email Account as the default outgoing account.

Load it (safe to repeat: it replaces the demo rows and never makes a second set). The password for the demo users comes from an environment variable. It is never printed or written to a file; Frappe keeps only the usual password hash:

```bash
export SCHED_DEMO_PASSWORD='choose-a-password'
bench --site your-site.example.com set-config scheduler_allow_demo 1     # if developer_mode is off
bench --site your-site.example.com execute benchpress_scheduler.demo.load.run
```

This creates four demo users (`demo.admin`, `demo.host1`, `demo.host2`, `demo.host3`, all at `example.com`), one team (`demo-sales`), five event types, four schedules, a handful of upcoming bookings (a pending request, a webinar with three seats) and **about 70 invented past bookings over the last 90 days** so Reports has something to show: weekdays at realistic hours, a gentle upward trend, about 10 percent cancelled with a reason, about 6 percent marked as no-shows, and webinar sessions with several seats. The history follows the same pattern on every load, dated back from the day you load it. The load also adds a webhook subscription: with developer mode on, an active one to `http://127.0.0.1:8099/hook` for `examples/webhook_receiver.py` (its secret is written to `/tmp/sched-demo-webhook.secret` on the bench machine); without developer mode, where http and local addresses are refused, a switched-off placeholder for `https://hooks.example.invalid/benchpress` that you replace with your own receiver. It also adds the "Demo outbox" email account, and turns on `mute_emails` and `scheduler_demo_mode` in that site's config, so no mail leaves the site and no mail, webhook or CRM job is queued by the load.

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
