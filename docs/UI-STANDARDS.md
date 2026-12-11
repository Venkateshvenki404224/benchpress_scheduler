# UI standards

Every rule the Benchpress Scheduler interface follows: the host app (`/scheduler`), the booking pages (`/book`), the embeds and the emails. Each rule has its source, the check that enforces it, and one line on how to follow it. The look itself (tokens, type, controls, motion) is fixed in [DESIGN.md](../DESIGN.md); this page is about the rules around it.

This page states what was measured and when. It makes no claim beyond those measurements: a rule with a check that has not run yet says so in [What was measured](#what-was-measured).

## Where the checks live

| Check | What it is | How to run it |
|---|---|---|
| `yarn test` | Vitest unit tests, `frontend/src/**/*.vitest.ts` | `yarn test` in `frontend` |
| `yarn type-check` | `vue-tsc --noEmit` | `yarn type-check` in `frontend` |
| `yarn check:kit` | `frontend/scripts/check-ui-kit.mjs`: reads every template and fails on a `reka-ui` import outside `src/components/ui`, a raw control outside the kit, or a kit component without its Reka import, header links, vitest, `index.ts` export or README row | `yarn check:kit` in `frontend` |
| `yarn check:design` | `frontend/scripts/check-design.mjs`: fails on a colour, font or palette literal outside `src/design/tokens.css`, on `uppercase`, `tracking-`, `@apply` or an alpha tint | `yarn check:design` in `frontend` |
| `yarn check:bundle` | `frontend/scripts/check-bundle.mjs`: gzip size of the guest and host closures against the budget | `yarn check:bundle` after `yarn build` |
| Python tests | `benchpress_scheduler/tests/test_*.py` | `bench --site <site> run-tests --app benchpress_scheduler` |
| Browser specs | Playwright specs kept outside this repository, in the QA workspace beside it: `qa/e2e/tests/ui/*.spec.ts`, `qa/e2e/tests/ux-timing.spec.ts`, `qa/e2e/tests/embed.spec.ts` | `npx playwright test <spec>` in `qa/e2e`, against a running site |
| Design lint | A static design linter kept in the workspace that builds this app, not shipped in this repository. It reads `frontend/src` in app scope and the email templates in component scope. A finding is blocking (never waived), needs a fix or a written waiver, or is a warning | Run by the design and QA roles; the target is 0 blocking findings. A waiver is a plain CSS comment under the stamp in `frontend/src/style.css` naming the rule, the evidence and the reason; at most 3, none granted so far |
| Link check | `qa/tools/check_links.py` opens every URL on this page and in `frontend/src/components/ui/README.md` | `python3 -I qa/tools/check_links.py` |

## Accessibility and behaviour (STD-01 to STD-14)

### STD-01 WCAG 2.2 level AA

- **Rule:** the interface meets WCAG 2.2 level AA: 4.5:1 text contrast, 3:1 for control edges and fills, visible focus, nothing said by colour alone.
- **Source:** https://www.w3.org/TR/WCAG22/
- **Enforced by:** `qa/e2e/tests/ui/axe.spec.ts` (every route, light and dark); `frontend/src/design/__tests__/brand-vectors.vitest.ts` (every tenant colour in `benchpress_scheduler/design/brand-vectors.json` passes 4.5:1 text and 3:1 edge in both modes); `frontend/src/design/__tests__/tokens.vitest.ts`; the manual items under STD-04, STD-08 and STD-11.
- **How to follow:** use the tokens of DESIGN.md as they are; they were picked to pass, and a new colour pair needs its contrast written in DESIGN.md first.

### STD-02 axe on every route

- **Rule:** axe runs on every route, in light and dark, and again with each dialog, menu and popup open, with the tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`. One test proves the `target-size` rule ran. The target is 0 violations.
- **Source:** https://playwright.dev/docs/accessibility-testing and https://github.com/dequelabs/axe-core/blob/develop/doc/rule-descriptions.md
- **Enforced by:** `qa/e2e/tests/ui/axe.spec.ts` (test "axe ran the target-size rule (WCAG 2.5.8)"), with the route list and overlays in `qa/e2e/tests/ui/routes.ts`.
- **How to follow:** when you add a route, a dialog or a menu, add it to `routes.ts` with the steps that open it.

### STD-03 Keyboard patterns

- **Rule:** each kit component passes the keyboard contract of its APG pattern: dialog, alert dialog, menu button, combobox, listbox, tabs, switch, radio group, tooltip, date picker. The navigation drawer and the booking sheet trap focus.
- **Source:** https://www.w3.org/WAI/ARIA/apg/patterns/
- **Enforced by:** one spec per pattern, `qa/e2e/tests/ui/apg-dialog.spec.ts`, `apg-alertdialog.spec.ts`, `apg-menu-button.spec.ts`, `apg-combobox.spec.ts`, `apg-listbox.spec.ts`, `apg-tabs.spec.ts`, `apg-switch.spec.ts`, `apg-radio.spec.ts`, `apg-tooltip.spec.ts`, `apg-datepicker.spec.ts`; the embed walk in `qa/e2e/tests/embed.spec.ts`; each kit vitest under `frontend/src/components/ui/__tests__/`.
- **How to follow:** never build a control in a page; use the `Ui*` component whose README row names the pattern you need.

### STD-04 The calendar speaks

- **Rule:** the calendar announces the month when it changes, in a polite live region (Reka's Calendar has none, so the kit adds it), and every day that cannot be picked has a text reason.
- **Source:** https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/examples/datepicker-dialog/
- **Enforced by:** `frontend/src/components/ui/UiCalendar.vitest.ts` (tests "announces the month in a polite live line only when it changes" and "gives every day that cannot be picked a text reason"); `qa/e2e/tests/ui/apg-datepicker.spec.ts`; axe with the calendar open.
- **How to follow:** pass the reason for an unavailable day to `UiCalendar`; do not hide days with colour only.

### STD-05 Forms

- **Rule:** validate on submit; after a failed submit, re-check a field when it is left, never while typing. A form with more than 3 fields shows a summary at the top that takes focus; a shorter one focuses the first wrong field. The message sits by its field, tied with `aria-describedby`. What the person typed stays.
- **Source:** https://design-system.service.gov.uk/patterns/validation/ and https://www.nngroup.com/articles/errors-forms-design-guidelines/
- **Enforced by:** `qa/e2e/tests/ui/forms.spec.ts` (submit empty on the event type editor, the invite dialog, Settings and the guest booking form); `frontend/src/components/ui/__tests__/wave0b/UiForm.vitest.ts` and `UiField.vitest.ts`.
- **How to follow:** wrap the form in `UiForm` and every control in `UiField` with its `error`; the error line gets `data-testid="<control testid>-error"`.

### STD-06 Error text

- **Rule:** an error says what went wrong and what to do. It never says "please", "invalid", "oops" or "sorry", and never shows a raw server sentence.
- **Source:** https://design-system.service.gov.uk/components/error-message/
- **Enforced by:** `frontend/src/copy-rules.vitest.ts` (greps every `__()` string); for mail strings, `benchpress_scheduler/tests/test_mail_copy.py`.
- **How to follow:** write the error as "<what happened>. <what to do>.", for example "That time was just taken. Pick another time."

### STD-07 Loading

- **Rule:** nothing shows for the first second; after that a skeleton in the final layout; a spinner only inside a button. No "No records" text before the data arrives.
- **Source:** https://www.nngroup.com/articles/skeleton-screens/
- **Enforced by:** `qa/e2e/tests/ui/states.spec.ts` (delayed network on every data screen).
- **How to follow:** put the region in `UiDataState` and give it a skeleton shaped like the content; never write your own loading branch.

### STD-08 Empty states

- **Rule:** an empty state says what is empty, why it matters, and offers one action that starts the task.
- **Source:** https://www.nngroup.com/articles/empty-state-interface-design/
- **Enforced by:** `qa/e2e/tests/ui/states.spec.ts` (a screenshot of every data screen with no data) and a visual review of those screenshots.
- **How to follow:** use `UiEmptyState` with a title, one sentence and one `UiButton` or `UiLink`.

### STD-09 Target size

- **Rule:** every target is at least 24 by 24 CSS px; on the guest pages and under `(pointer: coarse)` at least 44 px. Desktop controls are 32 to 40 px tall.
- **Source:** https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html ; https://developer.apple.com/design/human-interface-guidelines/accessibility ; https://support.google.com/accessibility/android/answer/7101858
- **Enforced by:** `qa/e2e/tests/ui/targets.spec.ts` (measures every button, link, option and day cell; 44 px on `/book` under phone emulation, 24 px elsewhere); axe's `target-size` rule.
- **How to follow:** use the kit sizes (`sm`, `md`, `lg`, `touch`); a text link in a row keeps a 24 px hit area.

### STD-10 Reflow

- **Rule:** no sideways scroll at 320 px on any page. Tables restack on a phone so the naming column and the action stay in view. Screens are checked at 390, 768, 1366 and 1920 px.
- **Source:** https://www.w3.org/WAI/WCAG22/Understanding/reflow.html
- **Enforced by:** `qa/e2e/tests/ui/reflow.spec.ts` (`scrollWidth <= clientWidth` at 320 by 800 on every route); `qa/e2e/tests/ui/widths.spec.ts` (screenshots at the four widths, light and dark).
- **How to follow:** let content wrap; give long values `overflow-wrap: anywhere` instead of a fixed width.

### STD-11 Focus is visible and never hidden

- **Rule:** focus is always visible (a 2 px `--color-focus` outline on `:focus-visible`) and never fully covered by the sticky header, the editor save bar, the offline banner or a toast.
- **Source:** https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html and https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html
- **Enforced by:** `qa/e2e/tests/ui/focus.spec.ts` (tabs through every route and fails when the focused element's centre is covered); `frontend/src/design/__tests__/tokens.vitest.ts` (base.css keeps the focus ring); the design lint (a missing `:focus-visible` style is blocking).
- **How to follow:** never write `outline: none`; set `scroll-padding` on the scrolling container to the height of its sticky bars.

### STD-12 Motion

- **Rule:** 120, 220 and 420 ms only; only `opacity` and `transform` animate, never `width`; every transform or keyframe has a reduced-motion fallback.
- **Source:** https://developer.mozilla.org/en-US/docs/Web/CSS/@media/prefers-reduced-motion and https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html
- **Enforced by:** `frontend/src/design/__tests__/tokens.vitest.ts` (test "motion is 120, 220 and 420 ms only"); `qa/e2e/tests/ui/motion.spec.ts` (main journeys with `reducedMotion: 'reduce'`, and a scan of the built CSS for motion on `width`); the design lint (motion without a reduced-motion variant, and motion on a layout property, are blocking).
- **How to follow:** use `duration-micro`, `duration-short` or `duration-long` with the `ease-*` tokens; base.css already ends every change at once under reduced motion.

### STD-13 This page

- **Rule:** one page lists every rule with its link, where it is enforced and how to add a component. It is linked from the README's documentation table and from [DEVELOPMENT.md](DEVELOPMENT.md).
- **Source:** the conformance section of WCAG 2.2, the target this page reports against: https://www.w3.org/TR/WCAG22/#conformance
- **Enforced by:** `qa/tools/check_links.py` (every URL here opens); the done gate compares this file byte for byte with its copy in the planning folder (`cmp`).
- **How to follow:** a new rule gets a section here with all four lines before the code that follows it is merged.

### STD-14 Checks in CI

- **Rule:** every pull request runs the type check, vitest, `check:kit`, `check:design`, the build, `check:bundle` and the Python tests. The browser specs, axe and the email render run at the release gate.
- **Source:** https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions
- **Enforced by:** [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) (frontend job and server tests job).
- **How to follow:** run the same commands locally before you push; a step that fails in CI fails the pull request.

## The kit rule

- **Rule:** screens use only the `Ui*` components in `frontend/src/components/ui`, each built on a Reka UI primitive; where Reka has no such part (button, link, badge, panel, skeleton, empty state, table) the component uses Reka's `Primitive` with `as` and `asChild`. No raw `<button>`, `<input>`, `<textarea>`, `<select>`, `<dialog>`, `<a>` or `<RouterLink>` in a page or feature component; no widget `role`, `tabindex="0"` or `@click` on a non-interactive tag; no other component library. Only `components/ui` imports `reka-ui`. Every destructive or hard-to-undo action asks through `UiAlertDialog`, focus on the safe button.
- **Source:** https://reka-ui.com/docs/overview/introduction and https://www.w3.org/WAI/ARIA/apg/patterns/alertdialog/
- **Enforced by:** `yarn check:kit`; the kit vitests; `qa/e2e/tests/ui/apg-alertdialog.spec.ts`. The only raw elements allowed are listed in `frontend/src/components/ui/exceptions.json` and its README: a native `<table>` inside `UiTable`, a hidden file input inside `UiFileField`, the embed loader `public/embed.js`, the SVG chart in `components/host/reports/BookingsChart.vue`, and native `<form>`, `<label>` and `<a>` inside `UiForm`, `UiField` and `UiLink`.
- **How to follow:** if no kit component fits, ask for one; do not hand-make it in a page. See [How to add a component](#how-to-add-a-component).

## The token rule

- **Rule:** `frontend/src/design/tokens.css` is the only file with a colour, font, size, radius, shadow, duration or z-index literal; colours are `oklch()`. Pages use the Tailwind names of `tailwind.theme.js` (each a `var()`), never a stock palette class, `uppercase`, `tracking-`, `@apply` or an alpha modifier on a colour. At most 2 font families, self-hosted with their licence. Times and counts use tabular figures. One accent, used only where it means something, and never as the only signal. Tenant branding overrides the accent at run time through `design/brand.js`, with its contrast correction.
- **Source:** [DESIGN.md](../DESIGN.md); https://www.w3.org/TR/css-color-4/#ok-lab ; https://developer.mozilla.org/en-US/docs/Web/CSS/Using_CSS_custom_properties ; https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html
- **Enforced by:** `yarn check:design`; `frontend/src/design/__tests__/tokens.vitest.ts` (every DESIGN.md token against `tokens.css`, the default accent against `design/brand-defaults.json`, the theme cannot express `transition-all` or an alpha tint); `frontend/src/design/__tests__/brand-vectors.vitest.ts` and `oklch.vitest.ts` (tenant colours); `qa/e2e/tests/ui/tenant-regression.spec.ts` (a saved tenant colour looks the same before and after); the design lint (a colour literal outside the token file is blocking).
- **How to follow:** if you need a value that has no token, add the token to DESIGN.md and `tokens.css` first, with its light and dark value and its contrast.

## Copy rules

- **Rule:** every user-facing string goes through `__()`; dates and times use `Intl` with the viewer's zone and locale. Sentence case. No buzzwords (`seamless`, `robust`, `empower`, `unlock`, `effortless`, `supercharge`, `leverage`, `streamline`, `elevate`, `cutting-edge`, `game-changing`). No em or en dash, no emoji as an icon, no placeholder name, no invented number, no "sent" state before the server says so. The product says Benchpress Scheduler; the list of names that must never appear is kept in the brand check, not repeated on this page. A rule-based feature is never called AI. A host is never shown an admin's name: the words are "a Scheduler admin in your workspace".
- **Source:** https://design-system.service.gov.uk/components/error-message/ ; https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Intl/DateTimeFormat
- **Enforced by:** `frontend/src/copy-rules.vitest.ts` (banned words and buzzwords in every `__()` string); `qa/tools/brand_grep.sh` (built assets, email templates, the `/book` HTML and every `__()` string); `benchpress_scheduler/tests/test_mail_copy.py` (no dash, emoji or middle dot in templates and subjects); `qa/e2e/tests/ui/admin-first.spec.ts` (no admin name inside any `waiting-admin-<key>` element).
- **How to follow:** write the shortest sentence that says what happened and what to do next, wrap it in `__()`, and read it once at 390 px.

## Other rules each screen follows

| Rule | Source | Enforced by | How to follow |
|---|---|---|---|
| Five states on every data screen: loading, empty, error, permission denied, offline, plus ready | https://www.nngroup.com/articles/empty-state-interface-design/ | `qa/e2e/tests/ui/states.spec.ts` | Put the region in `UiDataState`; it owns all five. |
| A status message is announced without moving focus; errors are assertive and stay | https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html | `frontend/src/components/ui/__tests__/wave0a/UiToaster.vitest.ts` | Use `lib/toast.ts`; show a success toast only when the result is not visible on screen. |
| Light and dark from the same tokens; Light, Dark and System choice kept | https://developer.mozilla.org/en-US/docs/Web/CSS/color-scheme | `tokens.vitest.ts`; `qa/e2e/tests/ui/widths.spec.ts` (both modes); `qa/e2e/tests/ui/axe.spec.ts` (both modes) | Never set a colour for one mode only; use the token. |
| Right-to-left safe layout | https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_logical_properties_and_values ; https://www.w3.org/International/questions/qa-html-dir | Review; `UiProvider` passes `dir` to every Reka part | Use `ms-`, `me-`, `ps-`, `pe-`, `start`, `end`. |
| No request to another origin from the UI (the integrations' own sign-in pages and the optional Turnstile check apart) | https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP | `qa/e2e/tests/ui/network.spec.ts` | Self-host every file; no CDN, font service or analytics. |
| Bundle budget: guest booking closure at most 150 kB gzip JS and 30 kB CSS; host dashboard at most 115 kB JS | https://web.dev/articles/performance-budgets-101 | `yarn check:bundle` | Import heavy parts lazily on the host side; keep the guest shell small. |
| Loading speed on the booking page: LCP at most 2.5 s, CLS at most 0.1 on a phone profile | https://web.dev/articles/vitals | `qa/tools/perf.sh` | Give images their size; do not shift the layout when data arrives. |
| Timed tasks: a host creates and shares an event type in under 60 s; an invitee books on a 390 px phone in under 30 s and 3 decisions; a host changes one day's hours in under 30 s; reschedule from the email in under 30 s; an admin finishes the workspace setup in under 10 min | https://en.wikipedia.org/wiki/Keystroke-level_model | `qa/e2e/tests/ux-timing.spec.ts` (a paced script: 280 ms per key, 2.5 s before each pointing step, median of three runs; not a user study) | Do not add a step, a field or a confirmation to these journeys without measuring it again. |

## How to add a component

1. **Pick the Reka primitive.** Find the part on https://reka-ui.com/docs/overview/introduction. If Reka has none (button, link, badge, panel, table), build on Reka's `Primitive` with `as` and `asChild`. Put the file in `frontend/src/components/ui/Ui<Name>.vue`; nothing outside this folder imports `reka-ui`.
2. **Write the header links.** The first comment of the file says what the component is for, then a `// Reka:` line with its Reka docs page, then an `// APG:` line with its WAI-ARIA pattern page (or `// APG: none (<reason>)`), then `// Keyboard:` with the keys it answers. `UiAlertDialog.vue` is the model: `// Reka: https://reka-ui.com/docs/components/alert-dialog` and `// APG: https://www.w3.org/WAI/ARIA/apg/patterns/alertdialog/`.
3. **Use tokens only.** Classes from `tailwind.theme.js` and `var(--...)` from `tokens.css`; no colour, font, size or duration literal. No user-facing string inside the component: labels come in through props or slots, built-in labels through `UiProvider` and `__()`. Pass `data-testid` and other attributes to the focusable element. Targets at least 24 px, 44 px with `size="touch"` and under a coarse pointer; the focus ring comes from base.css.
4. **Write the vitest.** Add `frontend/src/components/ui/__tests__/Ui<Name>.vitest.ts`: role and name, the keyboard contract, the `data-testid` landing on the focusable element, and that the header links are present.
5. **Add the README row and the export.** Export it from `components/ui/index.ts` and add a row to `components/ui/README.md` with its Reka link, APG link and keyboard contract. A raw element it truly needs goes into `exceptions.json` and the README's exception table, which only the kit owner changes.
6. **Run `yarn check:kit`.** Then `yarn check:design`, `yarn type-check`, `yarn test` and `yarn build`, and look at the component in light and dark at 390 and 1366 px. A new APG pattern also needs its `qa/e2e/tests/ui/apg-<pattern>.spec.ts`.

## Email

The six emails (confirmation, request received, rescheduled, cancelled, reminder, calendar reconnect) share one layout under `benchpress_scheduler/templates/emails/`. The rules:

- One column of 600 px at most, table-based, with a 600 px ghost table for classic Outlook. Light only (`color-scheme: light only`), hardened for clients that force dark. No pure white or black.
- Colours come from one mail token dict, `benchpress_scheduler/notify/tokens.py`, in hex, equal to the light values of `tokens.css` within one 8-bit step per channel. The one accent use is the primary button.
- A bulletproof button: a table cell with the fill and a link that fills the cell, with an Outlook fallback. No button when there is nothing to do.
- Inlined CSS; a written plain-text part that reads well on its own; `lang`, `role="presentation"` on layout tables, one `h1`, real `p`, alt text on the logo, underlined links.
- Links go only to `/book` and `/scheduler` pages, never to `/desk`. The manage link never appears in the host copy or the calendar file.
- Email cannot meet three page rules as written (colour only through tokens, no sideways scroll set on the page, a visible focus ring), because mail clients drop `<style>` rules and need inline colours. This is recorded as a project decision in DESIGN.md, not a waiver: email is checked against the email reading of those rules by the email tests, and the design lint still runs on the template source in component scope with 0 blocking findings as the target.
- **Enforced by:** `benchpress_scheduler/tests/test_mail_layout.py` (token dict against `tokens.css`, multipart text part, no manage link in the host copy, hostile input escaped); `test_mail_brand.py` (tenant colour contrast on the button, Outlook blocks survive inlining); `test_mail_copy.py`; `test_mail_render.py` (every HTML under 102,000 bytes, no `/desk` link, `lang` and `role="presentation"` present); `qa/e2e/tests/ui/email-render.spec.ts` (every kind at 320, 375 and 600 px, forced dark, the time block and button inside the first 700 px at 375 px, axe on the rendered files).

### CSS features the templates use

One line per feature, with its support table on caniemail. A template that needs a feature not listed here adds its line first.

| Feature | Used for | Support |
|---|---|---|
| `<style>` in the head | the 480 px layout, the focus rule, forced-dark rules | https://www.caniemail.com/features/html-style/ |
| `@media (max-width)`, `@media screen` | the 480 px layout; `@media screen` holds the forced-dark `[data-ogsc]` rules so the inliner keeps them as written | https://www.caniemail.com/features/css-at-media/ |
| Class selector | rules inside the media query | https://www.caniemail.com/features/css-selector-class/ |
| Attribute selector | `[data-ogsc]` rules for forced dark | https://www.caniemail.com/features/css-selector-attribute/ |
| `:focus-visible` | the link focus ring where supported | https://www.caniemail.com/features/css-pseudo-class-focus-visible/ |
| `color-scheme` property | light only | https://www.caniemail.com/features/css-color-scheme/ |
| `background-color` | page, card, time well, button | https://www.caniemail.com/features/css-background-color/ |
| `border` | the hairlines between rows (the column has no border since the finish review, one box per mail) | https://www.caniemail.com/features/css-border/ |
| `border-radius` | time well, button (square in classic Outlook) | https://www.caniemail.com/features/css-border-radius/ |
| `padding` | cells and the button | https://www.caniemail.com/features/css-padding/ |
| `width` | the 600 px column, the full-width button under 480 px | https://www.caniemail.com/features/css-width/ |
| `max-width` | the 600 px column | https://www.caniemail.com/features/css-max-width/ |
| `height` | the 48 px button cell | https://www.caniemail.com/features/css-height/ |
| `max-height` | hiding the preheader | https://www.caniemail.com/features/css-max-height/ |
| `font-size` | the type sizes | https://www.caniemail.com/features/css-font-size/ |
| `font-weight` | headings, labels, the button | https://www.caniemail.com/features/css-font-weight/ |
| `line-height` | the type sizes | https://www.caniemail.com/features/css-line-height/ |
| `text-decoration` | underlined links, the struck-through old time | https://www.caniemail.com/features/css-text-decoration/ |
| `text-align` | the button label | https://www.caniemail.com/features/css-text-align/ |
| `display` | block links under 480 px | https://www.caniemail.com/features/css-display/ |
| `display: none` | hiding the preheader | https://www.caniemail.com/features/css-display-none/ |
| `overflow` | hiding the preheader | https://www.caniemail.com/features/css-overflow/ |
| `opacity` | hiding the preheader | https://www.caniemail.com/features/css-opacity/ |
| `overflow-wrap` | long addresses | https://www.caniemail.com/features/css-overflow-wrap/ |
| `word-break` | long addresses | https://www.caniemail.com/features/css-word-break/ |
| `box-sizing` | the full-width button | https://www.caniemail.com/features/css-box-sizing/ |
| `margin` | the body reset and paragraph spacing | https://www.caniemail.com/features/css-margin/ |
| `border-collapse` | the layout tables | https://www.caniemail.com/features/css-border-collapse/ |
| `table-layout` | the fixed 600 px column | https://www.caniemail.com/features/css-table-layout/ |
| `outline`, `outline-offset` | the link focus ring in the `a:focus-visible` rule | https://www.caniemail.com/features/css-outline/ and https://www.caniemail.com/features/css-outline-offset/ |
| `text-decoration-thickness` | the thicker underline in the `a:hover` and `a:active` rule | https://www.caniemail.com/features/css-text-decoration-thickness/ |
| `:hover`, `:active` | the link underline on hover and press | https://www.caniemail.com/features/css-pseudo-class-hover/ and https://www.caniemail.com/features/css-pseudo-class-active/ |
| `-webkit-text-size-adjust` | stops iOS Mail from enlarging the text (no caniemail feature page; the search finds none) | https://www.caniemail.com/search/?s=text-size-adjust |
| Inline `color` | text, links, button label (no caniemail feature page; the search finds none) | https://www.caniemail.com/search/?s=color |
| Inline `font-family` | `'IBM Plex Sans'` then the system sans, no web font loaded (no caniemail feature page) | https://www.caniemail.com/search/?s=font-family |
| `mso-hide: all`, `mso-table-lspace`, `mso-table-rspace` and Outlook conditional comments | the hidden preheader, no extra table gaps, the ghost table and the button fallback in classic Outlook (Outlook-only; no caniemail feature page) | https://www.caniemail.com/search/?s=mso |

### HTML features the templates use

| Feature | Used for | Support |
|---|---|---|
| `color-scheme` meta tag | light only; the older `supported-color-schemes` name says the same for older Apple Mail | https://www.caniemail.com/features/html-meta-color-scheme/ |
| `viewport` meta tag | `width=device-width` so phone clients do not zoom the 600 px column out (no caniemail feature page) | https://www.caniemail.com/search/?s=viewport |
| VML `<v:roundrect>` and `<center>` | the button in classic Outlook only, inside `<!--[if mso]>` (no caniemail feature page) | https://www.caniemail.com/search/?s=vml |
| `lang` attribute | the site language | https://www.caniemail.com/features/html-lang/ |
| `role` attribute | `role="presentation"` on layout tables | https://www.caniemail.com/features/html-role/ |
| `<table>` | the layout | https://www.caniemail.com/features/html-table/ |
| `cellpadding` attribute | table reset | https://www.caniemail.com/features/html-cellpadding/ |
| `width` attribute | the ghost table, the logo | https://www.caniemail.com/features/html-width/ |
| `height` attribute | the logo | https://www.caniemail.com/features/html-height/ |
| `align` attribute | centring the column | https://www.caniemail.com/features/html-align/ |
| `<h1>` | the heading that states the outcome | https://www.caniemail.com/features/html-h1-h6/ |
| `<p>` | body text | https://www.caniemail.com/features/html-p/ |
| `<img>` | the tenant logo | https://www.caniemail.com/features/html-img/ |
| `bgcolor` attribute | the button and logo plate cells, for clients that drop CSS backgrounds (caniemail lists it as the `background` attribute family) | https://www.caniemail.com/features/html-background/ |
| `<wbr>` | break points after each "/" in the fallback address (supported in Apple Mail and Yahoo, partly in Gmail and Outlook; `overflow-wrap` stays as the fallback) | https://www.caniemail.com/features/html-wbr/ |
| `x-apple-disable-message-reformatting` and `format-detection` meta tags | stop Apple Mail rescaling the layout and turning dates and numbers into links (no caniemail feature page) | https://www.caniemail.com/search/?s=meta |
| PNG image | the logo file | https://www.caniemail.com/features/image-png/ |
| JPG image | the logo file | https://www.caniemail.com/features/image-jpg/ |

## What was measured

Measured up to 12 December 2026, during the interface redesign. The release gate records the final numbers for every check on this page; a check listed under "not run yet" proves nothing.

**Before the redesign** (commit `aed3158`, the before record):

- Design lint on `frontend/src`, app scope: 27 blocking findings (29 with the stamp check), 20 that need a fix or a waiver, 32 warnings. On the old email templates, component scope: 34 blocking findings.
- Bundle, gzip: guest booking closure 141.7 kB JS and 23.4 kB CSS; host dashboard closure 101.8 kB JS.
- 522 screenshots of every route at 390, 1366 and 1440 px, light and dark, as an admin, a host, signed out and with no Scheduler role.

**During the redesign so far:**

- `yarn test`: 189 of 189 passed after the first build on the new tokens. `yarn type-check`: 0 errors.
- `brand-vectors.vitest.ts`: each of the 12 tenant colours in `brand-vectors.json` passed 4.5:1 for text and 3:1 for control edges in light and dark.
- Guest CSS after the first build on the new tokens: 25.1 kB gzip (budget 30 kB).
- Embed popup keyboard walk at 1280 and 390 px: 38 of 38 checks passed; `qa/e2e/tests/embed.spec.ts` 2 of 2.

**Evidence run on the finished build** (11 December 2026, every suite after a demo reset; raw output in `qa/e2e/results/t48/`, write-up in `docs/ui-redesign/46-evidence.md`):

- Server tests: 812 ran, 4 failed. Two need a site that sends mail (the test site captures it); one is a probe scan that also reads test files; one was a leftover test user, and that module passes once the user is removed.
- `yarn test` 468 of 468, `yarn type-check` 0 errors.
- `ui` project: 895 tests, 788 passed, 64 failed, 43 skipped. Passing in full: email-render 78, reflow 41, targets 41, widths 82, network 43, motion 9, forms 4, roles 7, admin-first 3, apg-alertdialog, apg-combobox, apg-listbox, apg-menu-button, apg-switch, apg-tooltip. Not yet passing: axe (149 passed, 50 failed: 0 serious or critical findings is not met), apg-datepicker, apg-radio, apg-dialog, apg-tabs, focus (3 failed), states (2 failed, both since fixed on Branding), tenant-regression (its reference shot was lost).
- Timed tasks, 3 runs each: T1 to T7 and T3b within their targets; T8 not measured on this build (its script still expects the old People address).
- Design lint on `frontend/src`, app scope: 0 blocking findings, 0 that need a fix or a waiver, 0 warnings. Email templates, component scope: 0 blocking findings, 10 warnings (straight quotes in template comments).

**Close-out check, 12 December 2026** (container, after the review fixes): `yarn type-check` 0 errors; `yarn test` 480 of 480; `check:kit` 0 problems over 241 files; `check:bundle` every closure within budget (guest booking 111.2 kB JS and 17.6 kB CSS gzip, host dashboard 82.9 kB JS); `check:design` 2 colour literals, both in `components/guest/guestKit.ts`, so it does not pass yet. Design lint: app scope 0, 0, 0 over 133 files; email templates 0 blocking findings, 10 warnings.

**Not run yet:** CI on GitHub (the CI file has the new steps; nothing has been pushed). Email in real mail clients: not checked, because no client access was given; the email render spec checks rendered files in a browser, including forced dark.
