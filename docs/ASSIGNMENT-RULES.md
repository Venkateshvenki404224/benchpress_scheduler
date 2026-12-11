# Assignment rules

Who gets a round robin meeting. Benchpress Scheduler follows the method of Frappe's own **Assignment Rule**
(`frappe/automation/doctype/assignment_rule`, part of the Frappe Framework, so nothing else is installed), with
one change that scheduling needs: only a host who is **free at the time the customer picked** can get the meeting.

## The two methods

| Method | Who gets the meeting |
|---|---|
| **Round Robin** | The next host in turn, in the order of the list, who is free at that time. A host who is busy is skipped (no catch-up turn: the turn moves on from whoever got the meeting). After the last host the turn goes back to the first. |
| **Load Balancing** | The free host with the fewest **upcoming meetings**: bookings still ahead that are confirmed or waiting for confirmation, across every event type. A tie goes to the host higher in the list. |

Every round robin event type has its own method (event type editor, **Team** tab, "How the host is picked") and its
own list of rotating hosts, in turn order. Fixed hosts on a round robin event type join every meeting.

## Rules

An admin adds rules in **Settings › Assignment rules**. A rule has:

| Field | What it does |
|---|---|
| Title | A name you recognise, for example "Hardware questions". |
| Method | Round Robin or Load Balancing. |
| Event types | The round robin event types it covers. |
| Condition (optional) | A booking question and the answers that match, for example "Which product?" is Hardware or Billing. Matching ignores case and spaces; for a checkbox question any chosen answer can match. |
| Days (optional) | The weekdays it is active, by the **day of the meeting** in the workspace time zone. None means every day. |
| Hosts | The hosts it sends bookings to, in turn order. Each must be a rotating host on one of its event types. |
| Priority | When several rules fit, the highest number wins. |
| On / off | A rule that is off is skipped. |

## How a host is picked

1. **A reschedule** keeps the same host when they are free at the new time.
2. **Rules,** highest priority first. A rule fits when it covers the event type, the day of the meeting (workspace time
   zone) is one of its days (or it has none) and its condition matches the customer's answer (or it has none). The first rule that fits **and** has a
   free host picks one of its hosts by its method.
3. **The event type's own method,** over its own rotating hosts, when no rule fits or none of a fitting rule's hosts
   is free.

The times a customer sees do not change: a time shows when every fixed host is free and at least one rotating host
is free. The customer answers the booking questions after picking a time, which is why step 3 exists.

The booking remembers which rule assigned it. The booking sheet shows, under "Assigned by", "Rule: Hardware
questions", or the event type's method ("Round robin" or "Load balancing") when no rule did.

## Example

The Sales team's "Product demo" is round robin with Asha, Ravi and Meena, method Round Robin. It asks "Which product
is this about?" (Hardware, Software, Billing).

- Rule **Hardware questions**: Product demo, "Which product?" is Hardware, hosts Ravi then Meena, Round Robin,
  priority 10.
- A customer picks 10:00 and answers Hardware. Ravi and Meena are both free: Ravi gets it. The next Hardware booking
  goes to Meena, the one after to Ravi again.
- A customer answers Software: no rule fits, so the event type's own turn goes on: Asha, Ravi, Meena.
- A customer answers Hardware for a time when Ravi and Meena are both busy: the rule has no free host, so the event
  type's own turn picks from whoever is free.

## Upgrading from 0.2

Before 0.3.0 a round robin event type picked by priority, then bookings per weight over 30 days, then whoever was
booked longest ago. Migrating sets every round robin event type to **Round Robin**. The old priority and weight
values stay in the database; nothing reads them.
