# Benchpress Scheduler component kit

The rule: **use a `Ui*` component; never a native control with classes.** Every screen builds its controls from this folder (plan 40 section 4.2, D-03). Every component is built on a [Reka UI](https://reka-ui.com/docs/overview/introduction) primitive pinned at `reka-ui` 2.12.0; components without a Reka widget (button, link, badge, panel, skeleton, empty state, data state, table) use Reka's `Primitive` with `as` and `asChild`. Only this folder imports `reka-ui`.

Conventions for every component (31 section 2.5.1): a header comment with the Reka link, the APG link (or `APG: none (reason)`) and the keyboard contract; today's props kept; attributes and `data-testid` fall through to the focusable element; tokens only (no colour, font or size literal); no hard-coded user-facing string (labels come in as props or slots, built-in labels through `UiProvider` and `__()`); no `v-html`; a vitest under `__tests__/`.

A screen that needs a control not listed here asks sdev in `docs/ui-redesign/build-messages.md`. Not built, because no screen uses them: Slider, TagsInput, PinInput, HoverCard, Menubar, NavigationMenu, ScrollArea, Splitter, Tree, Carousel, swipe Drawer.

## Components

Status: **stub** = placeholder file from T-08 that renders its slot only; **existing** = today's wrapper, kept working until its ticket restyles it on the new tokens; the owner replaces the file and owns it from then on.

| Component | Wave, ticket, owner | Status | Reka | APG pattern | Keyboard contract |
|---|---|---|---|---|---|
| `UiProvider` | 0a, T-10, sdev | stub | [ConfigProvider](https://reka-ui.com/docs/utilities/config-provider) | none (configuration: renders no control) | None of its own. Sets dir, locale and translated built-in labels for every Reka part below it; in an embed it keeps popups inside the guest root. |
| `UiButton` | 0a, T-10, sdev | existing | [Primitive (as button, a, RouterLink)](https://reka-ui.com/docs/utilities/primitive) | [button](https://www.w3.org/WAI/ARIA/apg/patterns/button/) | Enter and Space activate. With `to` or `href` it is a link: Enter follows it. |
| `UiLink` | 0a, T-10, sdev | stub | [Primitive](https://reka-ui.com/docs/utilities/primitive) | [link](https://www.w3.org/WAI/ARIA/apg/patterns/link/) | Enter follows the link. |
| `UiDialog` | 0a, T-10, sdev | existing | [Dialog](https://reka-ui.com/docs/components/dialog) | [dialog-modal](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/) | Focus moves in on open; Tab and Shift+Tab stay inside; Escape closes; focus returns to the opener. |
| `UiAlertDialog` | 0a, T-10, sdev | stub | [AlertDialog](https://reka-ui.com/docs/components/alert-dialog) | [alertdialog](https://www.w3.org/WAI/ARIA/apg/patterns/alertdialog/) | Focus starts on the safe (cancel) button; Tab stays inside; Escape cancels; focus returns to the opener. |
| `UiDrawer` | 0a, T-10, sdev | stub | [Dialog (side left, right or bottom; plan D-10)](https://reka-ui.com/docs/components/dialog) | [dialog-modal](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/) | As UiDialog: focus trapped, Escape closes, focus returns to the opener. |
| `UiToaster` | 0a, T-10, sdev | existing | [Toast (ToastProvider, ToastViewport, ToastRoot)](https://reka-ui.com/docs/components/toast) | none (WCAG 4.1.3 status messages: <https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html>) | F8 moves focus to the toast region; Tab reaches a toast's action; Escape dismisses the focused toast. |
| `UiForm` | 0b, T-11, fe1 | stub | [Form (FormRoot)](https://reka-ui.com/docs/components/form) | none (native form; <https://www.w3.org/WAI/tutorials/forms/>) | Enter in a single-line field submits; after a failed submit focus moves to the first field with an error. |
| `UiField` | 0b, T-11, fe1 | stub | [Field (FieldRoot, FieldLabel, FieldDescription, FieldError)](https://reka-ui.com/docs/components/field) | none (label, help and error tied with aria-describedby; <https://www.w3.org/WAI/tutorials/forms/>) | None of its own; a click on the label focuses the control. |
| `UiInput` | 0b, T-11, fe1 | existing | [Field (FieldControl as-child on the native input)](https://reka-ui.com/docs/components/field) | none (native textbox) | Native text editing. |
| `UiTextarea` | 0b, T-11, fe1 | stub | [Field (FieldControl as-child on the native textarea)](https://reka-ui.com/docs/components/field) | none (native textbox) | Native text editing; Enter adds a line. |
| `UiCalendar` | 1b, T-17, fe2 | existing | [Calendar](https://reka-ui.com/docs/components/calendar) | [dialog-modal/examples/datepicker-dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/examples/datepicker-dialog/) | Arrows move by day and week; Page Up and Page Down by month; Home and End to the start and end of the week; Enter or Space picks. |
| `UiToggleGroup` | 1b, T-17, fe2 | stub | [ToggleGroup](https://reka-ui.com/docs/components/toggle-group) | [button](https://www.w3.org/WAI/ARIA/apg/patterns/button/) | Arrows move between items; Enter or Space toggles; Tab leaves the group. |
| `UiCollapsible` | 1b, T-17, fe2 | stub | [Collapsible](https://reka-ui.com/docs/components/collapsible) | [disclosure](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/) | Enter or Space on the trigger opens and closes. |
| `UiListbox` | 1b, T-17, fe2 | stub | [Listbox](https://reka-ui.com/docs/components/listbox) | [listbox](https://www.w3.org/WAI/ARIA/apg/patterns/listbox/) | Up and Down move; Home and End jump; typing jumps to a match; Enter or Space selects. |
| `UiStepper` | 1b, T-17, fe2 | stub | [Stepper (vertical, non-linear; plan D-08)](https://reka-ui.com/docs/components/stepper) | none (a list of steps with states; each step's action is a UiLink or UiButton) | Tab moves through each step's action; Enter follows it. |
| `UiNumberField` | 2, T-13, sdev | stub | [NumberField](https://reka-ui.com/docs/components/number-field) | [spinbutton](https://www.w3.org/WAI/ARIA/apg/patterns/spinbutton/) | Up and Down step; Page Up and Page Down take a large step; Home and End go to the minimum and maximum. |
| `UiFileField` | 2, T-13, sdev | stub | [Primitive; a hidden native input type=file driven by a UiButton (exception b)](https://reka-ui.com/docs/utilities/primitive) | none (native file input) | Enter or Space on the button opens the file picker. |
| `UiColorField` | 2, T-13, sdev | stub | [ColorField and ColorSwatchPicker (Listbox-based)](https://reka-ui.com/docs/components/color-field) | [listbox](https://www.w3.org/WAI/ARIA/apg/patterns/listbox/) | Arrows move between swatches and pick; Tab moves to the hex field, which takes #RRGGBB. |
| `UiPagination` | 2, T-13, sdev | stub | [Pagination](https://reka-ui.com/docs/components/pagination) | none (a nav landmark with aria-current on the page; <https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/>) | Tab moves through the page buttons; Enter or Space goes to the page. |
| `UiSelect` | 1a, T-15, sdev | existing | [Select](https://reka-ui.com/docs/components/select) | [combobox/examples/combobox-select-only](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/examples/combobox-select-only/) | Enter, Space or Down opens; arrows and typing move; Enter picks; Escape closes. |
| `UiCombobox` | 1a, T-15, sdev | existing | [Combobox](https://reka-ui.com/docs/components/combobox) | [combobox](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/) | Typing filters; Down opens and moves; Enter picks; Escape closes, then clears. |
| `UiPopover` | 1a, T-15, sdev | existing | [Popover (unmountOnHide)](https://reka-ui.com/docs/components/popover) | [dialog-modal](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/) | Enter or Space on the trigger opens; Escape closes and returns focus to the trigger (non-modal: Tab may leave). |
| `UiTooltip` | 1a, T-15, sdev | existing | [Tooltip](https://reka-ui.com/docs/components/tooltip) | [tooltip](https://www.w3.org/WAI/ARIA/apg/patterns/tooltip/) | Shows on focus and hover of its trigger; Escape hides it. |
| `UiMenu` | 1a, T-15, sdev | existing | [DropdownMenu](https://reka-ui.com/docs/components/dropdown-menu) | [menu-button](https://www.w3.org/WAI/ARIA/apg/patterns/menu-button/) | Enter, Space or Down opens; arrows move; typing jumps; Enter picks; Escape closes and returns focus. |
| `UiTabs` | 1a, T-15, sdev | existing | [Tabs](https://reka-ui.com/docs/components/tabs) | [tabs](https://www.w3.org/WAI/ARIA/apg/patterns/tabs/) | Left and Right move between tabs; Home and End jump; Tab moves into the panel. |
| `UiSwitch` | 1a, T-15, sdev | existing | [Switch](https://reka-ui.com/docs/components/switch) | [switch](https://www.w3.org/WAI/ARIA/apg/patterns/switch/) | Space or Enter toggles. |
| `UiCheckbox` | 1a, T-15, sdev | existing | [Checkbox](https://reka-ui.com/docs/components/checkbox) | [checkbox](https://www.w3.org/WAI/ARIA/apg/patterns/checkbox/) | Space toggles. |
| `UiRadioGroup` | 1a, T-15, sdev | existing | [RadioGroup](https://reka-ui.com/docs/components/radio-group) | [radio](https://www.w3.org/WAI/ARIA/apg/patterns/radio/) | Arrows move and pick; Tab enters and leaves the group. |
| `UiTable` | 1a, T-15, sdev | existing | [Primitive; a native table inside (exception a)](https://reka-ui.com/docs/utilities/primitive) | [table](https://www.w3.org/WAI/ARIA/apg/patterns/table/) | None of its own (a static table); controls in cells follow their own pattern. |
| `UiBadge` | 1a, T-15, sdev | existing | [Primitive](https://reka-ui.com/docs/utilities/primitive) | none (not interactive; always carries a text label) | None. |
| `UiPanel` | 1a, T-15, sdev | existing | [Primitive](https://reka-ui.com/docs/utilities/primitive) | none (not interactive) | None. |
| `UiSkeleton` | 1a, T-15, sdev | existing | [Primitive](https://reka-ui.com/docs/utilities/primitive) | none (aria-hidden placeholder; UiDataState announces the busy state) | None. |
| `UiEmptyState` | 1a, T-15, sdev | existing | [Primitive](https://reka-ui.com/docs/utilities/primitive) | none (not interactive; its action is a UiButton or UiLink) | None of its own. |
| `UiDataState` | 1a, T-15, sdev | stub | [Primitive](https://reka-ui.com/docs/utilities/primitive) | none (one region: loading, empty, error, forbidden, offline, ready; aria-busy while loading) | None of its own; its actions are UiButton. |
| `UiSeparator` | 1a, T-15, sdev | stub | [Separator](https://reka-ui.com/docs/components/separator) | none (a static separator is not focusable) | None. |
| `UiVisuallyHidden` | 1a, T-15, sdev | stub | [VisuallyHidden](https://reka-ui.com/docs/utilities/visually-hidden) | none (text for screen readers only) | None. |
| `UiAvatar` | 1a, T-15, sdev | stub | [Avatar](https://reka-ui.com/docs/components/avatar) | none (an image with a text fallback) | None. |

## Recorded exceptions (RK-09)

The only raw elements allowed, and only in the files named (plan 40 D-07). `exceptions.json` holds the same list; `scripts/check-ui-kit.mjs` (T-14) fails when the two differ or when a raw control appears anywhere else.

| Id | What | Elements | Files | Why |
|---|---|---|---|---|
| a | A native <table> inside UiTable | `table`, `caption`, `thead`, `tbody`, `tfoot`, `tr`, `th`, `td` | `src/components/ui/UiTable.vue` | The APG table pattern is the native table; Reka has no table part. |
| b | A visually hidden native <input type="file"> inside UiFileField, driven by a UiButton | `input[type=file]` | `src/components/ui/UiFileField.vue` | Reka has no upload part; the browser file picker needs the native input. |
| c | The embed loader public/embed.js | `*` | `../benchpress_scheduler/public/embed.js` | Plain JavaScript that runs on the customer's own page, outside the Vue app; it is not under src/ and is not scanned. |
| d | The SVG bar chart, its focusable bars and its own tooltip | `svg`, `rect[tabindex]`, `[role=tooltip]` | `src/components/host/reports/BookingsChart.vue` | A chart is drawn, not a control; each bar is focusable with a full text label and the tooltip repeats it. |
| e | Native <form>, <label> and <a> (plain text links in prose), rendered only through UiForm, UiField and UiLink | `form`, `label`, `a` | `src/components/ui/UiForm.vue`, `src/components/ui/UiField.vue`, `src/components/ui/UiLink.vue` | Native semantics are the accessible pattern; the wrappers own them so pages never write the raw tags. |

## Notes for builders

- `UiColorField` (T-13): Reka's ColorSwatchPicker is built on Listbox. The first demo story clicks a **radio** named `#0F766E` on Branding (`qa/e2e/tests/g23-story.spec.ts:71`, plan D-19), so T-13 either keeps radio semantics for the Branding swatches or changes that selector by a logged edit.
- Colours come from `src/design/tokens.css` through the Tailwind theme in `src/design/tailwind.theme.js` (`bg-paper`, `text-ink-2`, `border-edge`, `bg-accent text-accent-ink`, `bg-accent-soft`, `text-ok`, `rounded-control`, `shadow-2`, `duration-short`, `z-modal`). Alpha modifiers (`bg-accent/10`) and `transition-all` do not exist on purpose.
- Pickable colours (Branding, event types) come from `app/benchpress_scheduler/design/swatches.json`; the default tenant colour from `brand-defaults.json`.
