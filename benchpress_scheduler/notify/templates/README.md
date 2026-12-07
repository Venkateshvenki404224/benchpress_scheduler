# Mail templates

Look and words: `docs/45-design-notes.md` section 7 and 8. Contract: plan section 3.8.
Colour helpers: `../brand.py` (`mail_brand()`), render proof: `qa/shots/mail/render_mail.py`.

## Files

| File | Use |
|---|---|
| `base.html` | Shared shell: 4 px brand bar, logo (or brand name as text), heading, intro, details box, one button, links, footer. Always light, table based, inline CSS, 600 px max, fluid down to 360 px. |
| `confirmation.html`, `request_received.html`, `rescheduled.html`, `cancelled.html`, `reminder.html` | One kind each. Both copies (invitee, host) come from the same file through `audience`. Subjects are built in `notify/mail.py` from design notes section 7. |
| `plain.txt` | The `text/plain` alternative for every kind (same content, same order). Set `kind` in the context. |

Render with the file path relative to the app's parent folder, for example
`frappe.render_template("benchpress_scheduler/notify/templates/confirmation.html", ctx)`.
Every variable is escaped inside the templates with `|e`, so the result is safe even when the Jinja
environment does not autoescape. Never pass HTML in any variable and never add `|safe`.

## Context every template receives

| Name | Type | Notes |
|---|---|---|
| `audience` | `"invitee"` or `"host"` | Chooses the copy. |
| `brand` | dict | Build it with `brand.mail_brand(...)`. Keys: `name`, `logo_url` (absolute https URL or empty), `primary_color` (validated hex), `button_text_color` and `link_color` (derived for 4.5:1), `footer_text`, `show_powered_by`. "Powered by Benchpress Scheduler" shows only when `show_powered_by` is true. |
| `booking` | PublicBooking (plan 3.2) | Used: `event_title`, `location_type`, `location_text`, `join_url`. |
| `when_text` | str | Start to end in the recipient's zone, with the zone name. |
| `host_names` | str | "Demo Host One, Demo Host Two". |
| `short_date` | str | "Tue 8 Dec". Used by `request_received` and `cancelled`. |
| `ics_attached` | bool | Adds the "invite is attached" lines (invitee copy). False for a Pending request. |
| `pending` | bool | The booking is a request the host has not accepted yet: `rescheduled` says "Your request has moved". |

## Per audience

| Name | Audience | Notes |
|---|---|---|
| `manage_token_url` | invitee | `https://<site>/book/r#<token>`. Reschedule and cancel links. Body only, never in the `.ics`. Missing means no links. |
| `invitee_first_name` | invitee | `request_received` greeting. |
| `note` | invitee | Optional note from the host (`confirmation`). |
| `invitee` | host | `{name, email}`. |
| `answers` | host | List of `{label, value}` (plain text). |
| `booking_url` | host | `https://<site>/scheduler/bookings/<uid>`; the button and the "Open in Benchpress Scheduler" link. |

## Per kind

| Kind | Extra names |
|---|---|
| `confirmation` | `note` (invitee) |
| `request_received` | none |
| `rescheduled` | `old_when_text` (adds the struck-through "Was" row) |
| `cancelled` | `reason` (optional), `who_cancelled` (host copy, "Demo Invitee"), `book_again_url` (invitee button; pass it only when the event type is still active) |
| `reminder` | `relative` ("tomorrow", "in 1 hour"; chosen by the reminder offset, never computed here) |

The button is the video link (invitee, when `booking.join_url` is set), otherwise it is left out. For the host it is `booking_url`.
The details box shows "Link to follow in a separate email" while a Google Meet or Zoho Meeting link is not ready.
No template contains tracking pixels or remote images other than the logo.
