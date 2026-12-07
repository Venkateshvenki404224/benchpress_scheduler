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
page (one origin per line, for example `https://www.example.com`). An empty list lets any site frame it. Every other page
of the app, including the host app and the manage page, refuses to be framed.
