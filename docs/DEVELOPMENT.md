# Development

1. [Set up a bench](https://docs.frappe.io/framework/user/en/installation) on the `version-16` branch and run `bench start`.
2. In a new terminal, from the `frappe-bench` folder:

    ```sh
    bench get-app https://github.com/Venkateshvenki404224/benchpress_scheduler --branch main
    bench new-site scheduler.localhost --install-app benchpress_scheduler
    bench --site scheduler.localhost set-config developer_mode 1
    bench --site scheduler.localhost set-config scheduler_allow_demo 1          # demo data and its tests
    bench --site scheduler.localhost set-config scheduler_allow_local_webhooks 1 # webhooks to 127.0.0.1 (demo, tests)
    ```

    Then open `http://scheduler.localhost:8000/login`, sign in as Administrator and go to `/scheduler`. The app does not need Frappe's setup wizard; Desk offers it to Administrator, and you can skip it.

3. Change the frontend: in `apps/benchpress_scheduler/frontend` run `yarn` once, then `yarn build` after each change. It rebuilds `benchpress_scheduler/public/frontend`, `www/scheduler.html` (the host shell) and `www/book.html` (the guest shell). Commit the build output. The Vite dev server (`yarn dev`) is not wired to Frappe in this setup (no API proxy), so check changes through the bench at port 8000.
4. Run the tests on a test site, not on a site with real bookings:

    ```sh
    bench --site scheduler.localhost set-config allow_tests true
    bench --site scheduler.localhost run-tests --app benchpress_scheduler
    ```

    Frontend unit tests: `yarn test` in `frontend`.

## Architecture

-   [Frappe Framework](https://github.com/frappe/frappe) v16 for users, roles, permissions, email and background jobs. No ERPNext needed.
-   **Vue 3 with frappe-ui and Reka UI.** Reka UI is headless, so behaviour and accessibility come from it and the look is the app's own Tailwind styling. The built frontend is part of the repository, so installing needs no build step. No CDN scripts.
-   **Two shells:** the host app at `/scheduler` and the public pages at `/book`. The embed route can only be framed by the sites you list; everything else refuses to be framed.
-   **Time is UTC in the database;** slots are computed in the host's zone with the IANA database, so daylight saving is handled. Double bookings are prevented with locks and a database backstop.
-   **Private by default:** secrets live in Password fields, webhooks are signed, rate limits and a signed form stamp guard every public method, and the app loads no scripts from outside (unless a System Manager turns on the optional Cloudflare Turnstile bot check, see OPERATIONS.md).
-   **Tests:** the Python suite (`benchpress_scheduler/tests`) covers the engine, API, permissions, integrations and demo loader, and Vitest covers frontend units. The browser end-to-end specs (Playwright: host app, guest pages, phone widths, embed, the full demo story) are kept outside this repository.

## Roles

| Role | Can do |
|---|---|
| **System Manager** | Benchpress staff: Desk, the Google and Zoho client keys and redirect addresses, the demo data reset |
| **Scheduler Admin** | Everything a host can, plus Branding, Workspace settings (time zone, consent text, allowed websites), People (invite and switch off hosts), creating teams and choosing their members and managers, connecting Google and Zoho once a System Manager has saved the keys, webhooks and the activity log, and every event type, booking and report on the site |
| **Scheduler Host** | Their own profile, weekly hours and date overrides, event types, the bookings they host and their reports; connects their own calendar and mailbox. Sees (read only) the event types and per-host counts of teams they belong to |
| **Team manager** | A host marked as manager of a team: also edits the team's name and description and its event types, and sees the team's bookings and reports. Only an admin adds or removes members or changes who is a manager |
| **Invitee** | Needs no login. Books, reschedules and cancels from the page and from secret links in their email |

A host needs a host profile as well as the role: inviting someone from **People** creates both. System Managers keep Desk. Nobody else is sent there. Hosts and Scheduler Admins are Frappe *Website Users* (the two app roles have no Desk access), so they do not get Frappe's generic Desk API (the user list, Notes, ToDos), error tracebacks, or uploads other than PNG, JPG, GIF, PDF and office files; a user who also has System Manager stays a System User. The patch `hosts_are_website_users` moves existing hosts on migrate.
