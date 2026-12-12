# Design: Benchpress Scheduler

The locked system for the host app (`/scheduler`), the booking pages (`/book`), the embeds and the emails. Every screen shares it. Change it on purpose, in this file first; `app/frontend/src/design/tokens.css` then carries exactly these values.

## System
- Shape: app screen. Posture: restrained. Theme: custom ("Timetable": a printed timetable on warm paper, figures that line up, panels marked by a hairline).
- One font family, IBM Plex Sans (SIL OFL 1.1), self-hosted woff2 at 400, 500 and 600. Its digits are all one width, so times, counts and dates line up; time and count cells also set `font-variant-numeric: tabular-nums` for the fallback face. No second family; `--font-mono` is the system mono for code snippets only, with no file loaded.
- Neutrals share one warm hue (80) with a hint of chroma. Panels are `paper-2` with a 1 px `line` hairline and no shadow. No gradient, glow, accent stripe, card inside a card or tracked capitals.
- One accent, the tenant's colour (default #067764). It fills only the primary action, the selected day and the selected time; elsewhere it is link text or a soft tint. Status colours are quiet and always come with a text label.

## Tokens
Light is `:root`, dark is `.dark`. Every token keeps its hue in both modes (the accent group within 8-bit rounding, under 1 degree); dark paper sits at 16.5% lightness. The accent group is what `brand.js` derives for the default tenant colour (see Rulings), written as `brandVars` writes it (L and C to 5 decimals, H to 3). The last column is the contrast table (WCAG 2.2, sRGB): each pair's lowest ratio over the grounds `paper`, `paper-2` and `sunk`, light / dark. Text pairs need 4.5:1, control edges and fills 3:1.

| Token | Light | Dark | Lowest contrast, light / dark |
|---|---|---|---|
| `--color-paper` | `oklch(97.2% 0.006 80)` | `oklch(16.5% 0.008 80)` | page ground |
| `--color-paper-2` | `oklch(99.3% 0.003 80)` | `oklch(20.5% 0.009 80)` | panel, input and slot ground |
| `--color-sunk` | `oklch(94.8% 0.008 80)` | `oklch(13.5% 0.007 80)` | recessed ground: current nav item, toggle track, email time box |
| `--color-line` | `oklch(90% 0.008 80)` | `oklch(29% 0.01 80)` | hairline between areas, never a control edge |
| `--color-edge` | `oklch(62% 0.012 80)` | `oklch(55% 0.012 80)` | control edge 3.14 / 3.69 |
| `--color-ink` | `oklch(24% 0.014 80)` | `oklch(93% 0.008 80)` | text 14.07 / 14.54; on every `-soft` 14.09 / 11.92 |
| `--color-ink-2` | `oklch(46% 0.014 80)` | `oklch(74% 0.01 80)` | text 6.15 / 7.74; on `accent-soft` 6.29 / 6.40 |
| `--color-accent` | `oklch(50.93382% 0.09368 176.205)` | `oklch(50.93382% 0.09368 176.205)` | fill 4.70 / 3.26 |
| `--color-accent-ink` | `oklch(99.00117% 0.00544 183.034)` | `oklch(99.00117% 0.00544 183.034)` | text on `accent` 5.34 / 5.34 |
| `--color-accent-text` | `oklch(50.93382% 0.09368 176.205)` | `oklch(58.89023% 0.09383 176.234)` | text 4.70 / 4.55 |
| `--color-accent-soft` | `oklch(95.13304% 0.03013 175.941)` | `oklch(27.09662% 0.03982 176.356)` | tint behind selected rows |
| `--color-accent-strong` | `oklch(50.93382% 0.09368 176.205)` | `oklch(63.43374% 0.09384 175.789)` | text on `accent-soft` and grounds 4.70 / 4.50 |
| `--color-focus` | `oklch(50.93382% 0.09368 176.205)` | `oklch(58.89023% 0.09383 176.234)` | focus ring 4.70 / 4.55 |
| `--color-ramp-1` | `oklch(93.03998% 0.09321 176.352)` | `oklch(30.09311% 0.05619 176.159)` | chart step, always labelled |
| `--color-ramp-2` | `oklch(84.01247% 0.09396 175.848)` | `oklch(39.89795% 0.07334 176.199)` | chart step, always labelled |
| `--color-ramp-3` | `oklch(72.97797% 0.09328 176.596)` | `oklch(50.94403% 0.09349 176.174)` | chart step, always labelled |
| `--color-ramp-4` | `oklch(60.87406% 0.09333 176.361)` | `oklch(63.08126% 0.09437 175.851)` | chart step, always labelled |
| `--color-ramp-5` | `oklch(49.11001% 0.08987 176.279)` | `oklch(76.05963% 0.09379 176.058)` | chart step, always labelled |
| `--color-ok` | `oklch(47% 0.09 150)` | `oklch(76% 0.1 150)` | text, incl. on `ok-soft`, 5.59 / 7.18 |
| `--color-ok-soft` | `oklch(95% 0.03 150)` | `oklch(27% 0.04 150)` | status tint |
| `--color-warn` | `oklch(50% 0.1 75)` | `oklch(80% 0.1 75)` | text, incl. on `warn-soft`, 5.22 / 7.79 |
| `--color-warn-soft` | `oklch(95.5% 0.035 75)` | `oklch(28% 0.04 75)` | status tint |
| `--color-danger` | `oklch(50% 0.15 28)` | `oklch(74% 0.13 28)` | text, incl. on `danger-soft`, 5.54 / 6.10 |
| `--color-danger-soft` | `oklch(95% 0.025 28)` | `oklch(28% 0.05 28)` | status tint |
| `--shadow-1` | `none` | `none` | panels use the hairline |
| `--shadow-2` | `0 12px 32px -12px oklch(24% 0.014 80 / 0.22), 0 2px 6px oklch(24% 0.014 80 / 0.06)` | `none` | popover, menu, dialog only |

Mode-free, in `:root`: `--font-sans: "IBM Plex Sans", "IBM Plex Sans Fallback", ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif` (the fallback is local Arial with Plex's metrics, so the swap moves nothing; it draws no glyph of its own); `--font-body`, `--font-display` and `--font-outlier` are `var(--font-sans)`; `--font-mono: ui-monospace, "SF Mono", Menlo, Consolas, monospace` (system faces for code snippets, no file, not a second family). No `--font-figures`: times use `tabular-nums`.
Type, a fixed 1.2 ratio: `--text-xs: 0.75rem`, `--text-sm: 0.875rem` (host body, tables), `--text-md: 1rem` (guest body, every touch field), `--text-lg: 1.2rem`, `--text-xl: 1.44rem`, `--text-2xl: 1.728rem`. Weights 400, 500 (labels, buttons), 600 (headings, selected). Line height 1.5 for text, 1.25 for headings.
Space: `--space-3xs: 2px`, `--space-2xs: 4px`, `--space-xs: 8px`, `--space-sm: 12px`, `--space-md: 16px`, `--space-lg: 24px`, `--space-xl: 40px`, `--space-2xl: 64px`, `--space-3xl: 96px`. Shape: `--radius-control: 8px`, `--radius-surface: 12px`, `--radius-pill: 999px` (avatar, switch track), `--radius-card: var(--radius-surface)`, `--rule-hair: 1px`. Layers: `--z-base: 1`, `--z-raised: 10`, `--z-dropdown: 100`, `--z-sticky: 200`, `--z-sticky-nav: 300`, `--z-modal: 400`, `--z-toast: 500`, `--z-tooltip: 600`. The aliases `--color-paper-3`, `--color-muted`, `--color-rule`, `--color-error` and `--color-success` stay `var()` of `sunk`, `ink-2`, `line`, `danger` and `ok`.

## Controls
- Heights: 32 px (`sm`), 36 px (`md`, the default), 40 px (`lg`) on desktop; 44 px on guest pages and under `(pointer: coarse)`, with 16 px text in touch fields. No target under 24 x 24 px anywhere.
- Radius 8 px on every control and on the email time box, 12 px on panels and dialogs. Border: 1 px `edge` on inputs, selects, checkboxes, secondary buttons and slot buttons; `line` only between areas.
- Focus ring, once for all: `outline: 2px solid var(--color-focus); outline-offset: 2px` on `:focus-visible`, shown at once, never removed.
- Primary: `accent` fill, `accent-ink` text, weight 500. Secondary: `paper-2` fill, `edge` border, `ink` text. Quiet: `accent-text`, no border. Danger: `danger` text with an `edge` border; it confirms through an alert dialog.
- Segmented toggles (`UiToggleGroup`, e.g. 12h/24h): the track is `sunk`; the selected item is `paper-2` fill, `edge` border and weight 600. No solid ink block, so the accent stays the only strong fill.
- Calendar and slots, both modes: available days are `paper-2` with a `line` hairline and weight 600 (bold marks availability, not colour alone); slot buttons keep the `edge` border; the selected day and time are `accent` fill with `accent-ink` text (fill 3:1 to every ground: 4.70 / 3.26).

## Motion
- Only 120 ms (`--dur-micro`: hover, press, colour), 220 ms (`--dur-short`: popover, menu, tooltip, toast) and 420 ms (`--dur-long`: drawer). Easing `--ease-out: cubic-bezier(0.16, 1, 0.3, 1)` to enter, `--ease-in: cubic-bezier(0.7, 0, 0.84, 0)` to leave, `--ease-in-out: cubic-bezier(0.65, 0, 0.35, 1)` to move. Only `opacity` and `transform` animate, never `width` or `height`. Under `prefers-reduced-motion: reduce` every change ends at once.

## Exports
- `app/frontend/src/design/tokens.css` is the source of truth; `tailwind.theme.js` maps each name as `var()`, nothing else. A vitest checks every token named here against it.
- `app/benchpress_scheduler/design/brand-defaults.json`: `primary_color` `#067764`, `accent_color` (the lighter tint) `#479E8A`, on-fill text `#F8FDFC`, `surfaces` light paper `#F8F5F1`, paper-2 `#FEFDFA`, sunk `#F1EDE8`, ink `#231F18`; dark paper `#100E0A`, paper-2 `#191713`, sunk `#0A0806`, ink `#EBE7E2`. Email uses the light column in hex and `'IBM Plex Sans'` then the system sans.
- Reference maths for these numbers and the tenant vectors: `docs/ui-redesign/directions/mock/tokens-t03.mjs`.

## Rulings
**Reka.** A control is on Reka when it is a `Ui*` component in `app/frontend/src/components/ui` whose behaviour comes from a Reka UI primitive (https://reka-ui.com/docs/overview/introduction). Where Reka has no such part (button, link, badge, panel, skeleton, empty state, table), the component is built on Reka's `Primitive` with `as` and `asChild`. The owner's rule of Reka for every control stands over a preference for native controls; keyboard and screen-reader behaviour is kept and proved by the keyboard specs.

**Email (EML-01).** Mail clients drop `<style>` rules, `:focus-visible` and page overflow rules and need colours inline, so three page floor rules (no colour literal outside the token block, no sideways scroll set on `html` and `body`, a visible focus ring) cannot be met as written in an email. Floor rules are never waived, so this is a project decision, not a waiver: email is checked against the email reading of those rules (inline hex from one mail token dict equal to these tokens, a 600 px table layout that never scrolls sideways at 375 px, links and bulletproof buttons that keep the client's own focus) by the email tests, and the design linter still runs on the template source in component scope with 0 FAIL as the target. Email stays light (`color-scheme: light only`). One box per mail (T-54, finish review email 3): the time box (`sunk`, 8 px radius) is the mail's signature and its only box; the 600 px mail column around it keeps its `paper-2` ground but has no border and no radius at any width (it was a bordered 12 px card at 600 px, a card in a card; at 375 px it already had neither). Rows under the time box are separated by `line` hairlines only.

**Tenant colour** (`brand.js` and its Python port): every candidate keeps the tenant's OKLCH hue and chroma (chroma lowered 0.002 at a time only while outside sRGB), moves its lightness in 0.005 steps (darker in light, lighter in dark), is rounded to 8-bit hex, then measured in sRGB against all three grounds. Fill: 3:1. Text on the fill: `#F8FDFC` at 4.5:1, else the light `ink` (the amber rule), else the fill darkens until `#F8FDFC` reads. `accent-text` and `focus`: 4.5:1. `accent-soft`: lightness 95% (light) or 27% (dark), chroma at most 0.03 or 0.04. `accent-strong`: 4.5:1 on the soft tint and the grounds. Ramp: as shipped.

**Dashboard.** Booking rows end in a quiet text `UiLink`, not a bordered "Open" button; its accessible name carries the event, day and time ("Open Product webinar, Monday 14 December 09:00"), target at least 24 x 24 px. "Your links" never cuts a path at 768 px and wider: the path wraps at "/" or the column widens; shortening is allowed only below 768 px.
