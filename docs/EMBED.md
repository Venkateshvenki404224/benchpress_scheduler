# Embed a booking page

Paste this where the booking page should appear, with your own site and the event type's path. The Share tab of every
event type shows the exact snippet with a Copy button.

```html
<div data-benchpress-inline data-url="https://your-site.example.com/book/e/h/demo-host1/intro-call"></div>
<script async src="https://your-site.example.com/assets/benchpress_scheduler/embed.js"></script>
```

Optional attributes on the `div`: `data-name` and `data-email` to prefill the form, and `data-utm-source` (any
`data-utm-*`) to carry campaign tags. The script has no dependencies, adds an iframe and resizes it to fit.

The embed route is `/book/e/...`. It may be framed only by the sites listed under **Allowed websites** in the Workspace
page (one origin per line, for example `https://www.example.com`). **Add your website there first:** with an empty list
no other site can show the booking page (only this site itself can), so the snippet shows an empty frame until an admin
adds the site. This site itself is always allowed, whatever the list says. Every other page of the app, including the
host app and the manage page, refuses to be framed.

The booking page talks to the page around it with `postMessage`: `benchpress:resize` (its height), `benchpress:booked`
(`uid` and `start` after a booking) and `benchpress:close` (Esc in a popup). These messages go only to the origin of the
page that frames it, never to any window that asks, and `embed.js` accepts them only from its own frame and the booking
site's origin. If you listen for `benchpress:booked` yourself, check `event.origin` against your booking site.
