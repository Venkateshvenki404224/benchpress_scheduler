/**
 * Benchpress Care re-skin (R-01): Tailwind v3 preset. Vristo 3.0.0 look, ported from the Benchpress
 * platform UI (frappe-forge-rebrand/platform/dashboard/workspace/tailwind/tailwind.config.js), plus tenant
 * branding variables that boot sets at run time (theme/brand.js), plus every `bc-` name the SPA already uses.
 *
 * Rationale and rules: design/reskin/tokens.md. Contrast proof: `node design/reskin/tools/check-contrast.mjs`.
 *
 * HOW THE SPA USES IT (replaces design/tailwind.preset.js + the frappe-ui preset):
 *
 *   // app/frontend/tailwind.config.js
 *   import forms from '@tailwindcss/forms'
 *   import lucide from './node_modules/frappe-ui/tailwind/lucideIconsPlugin.js' // same `lucide-*` icon classes as today
 *   import care from './src/design/tailwind.preset.js'                           // this file, copied
 *   export default {
 *     presets: [care],                                  // frappe-ui's preset is NOT listed any more (tokens.md §2)
 *     content: ['./index.html', './src/**\/*.{vue,js,ts}'],
 *     plugins: [forms({ strategy: 'class' }), lucide],
 *   }
 *   // app/frontend/src/style.css = design/reskin/theme/care.css (copied); `frappe-ui/style.css` is no longer imported.
 *
 * Colour values live in CSS variables (care.css: `:root` light, `.dark` dark; brand.js: tenant), as
 * space-separated RGB so Tailwind's opacity modifier works: `bg-primary/10`, `border-line/60`.
 * Pages rarely need `dark:` variants: the variables switch.
 *
 * Plain ESM, no imports: Node imports it for the contrast check. Plugins are added in tailwind.config.js.
 */

const v = (name) => `rgb(var(--bc-${name}) / <alpha-value>)`

// ---------------------------------------------------------------- tones (status colours)
// A tone is { bg, ink, line, dot }. Values per mode are in care.css (--bc-<tone>-<part>).
export const TONES = ['neutral', 'info', 'success', 'warning', 'danger', 'attention', 'teal', 'critical', 'blocked']
const PARTS = ['bg', 'ink', 'line', 'dot']

// Literal class strings per tone, so Tailwind's JIT always emits them (this file sits inside the SPA's
// content glob). Same shape as T-01's `toneClasses`: existing imports keep working.
export const toneClasses = {
  neutral: { pill: 'bg-bc-neutral-bg text-bc-neutral-ink border-bc-neutral-line', dot: 'bg-bc-neutral-dot', text: 'text-bc-neutral-ink' },
  info: { pill: 'bg-bc-info-bg text-bc-info-ink border-bc-info-line', dot: 'bg-bc-info-dot', text: 'text-bc-info-ink' },
  success: { pill: 'bg-bc-success-bg text-bc-success-ink border-bc-success-line', dot: 'bg-bc-success-dot', text: 'text-bc-success-ink' },
  warning: { pill: 'bg-bc-warning-bg text-bc-warning-ink border-bc-warning-line', dot: 'bg-bc-warning-dot', text: 'text-bc-warning-ink' },
  danger: { pill: 'bg-bc-danger-bg text-bc-danger-ink border-bc-danger-line', dot: 'bg-bc-danger-dot', text: 'text-bc-danger-ink' },
  attention: { pill: 'bg-bc-attention-bg text-bc-attention-ink border-bc-attention-line', dot: 'bg-bc-attention-dot', text: 'text-bc-attention-ink' },
  teal: { pill: 'bg-bc-teal-bg text-bc-teal-ink border-bc-teal-line', dot: 'bg-bc-teal-dot', text: 'text-bc-teal-ink' },
  critical: { pill: 'bg-bc-critical-bg text-bc-critical-ink border-bc-critical-line', dot: 'bg-bc-critical-dot', text: 'text-bc-danger-ink' },
  blocked: { pill: 'bg-bc-blocked-bg text-bc-blocked-ink border-bc-blocked-line', dot: 'bg-bc-blocked-dot', text: 'text-bc-neutral-ink' },
}

// ---------------------------------------------------------------- statuses (unchanged from T-01)
// Every status: a label (always shown), a tone and a lucide icon class. Keys are lower-case server values.
export const statuses = {
  queue: {
    waiting: { label: 'Waiting', tone: 'neutral', icon: 'lucide-clock' },
    vitals_done: { label: 'Vitals done', tone: 'teal', icon: 'lucide-activity' },
    called: { label: 'Called', tone: 'attention', icon: 'lucide-megaphone' },
    recalled: { label: 'Called again', tone: 'attention', icon: 'lucide-megaphone' },
    'in consultation': { label: 'In consultation', tone: 'info', icon: 'lucide-stethoscope' },
    skipped: { label: 'Skipped', tone: 'warning', icon: 'lucide-skip-forward' },
    done: { label: 'Done', tone: 'success', icon: 'lucide-check' },
  },
  bed: {
    vacant: { label: 'Vacant', tone: 'success', icon: 'lucide-bed' },
    occupied: { label: 'Occupied', tone: 'info', icon: 'lucide-bed-double' },
    cleaning: { label: 'Cleaning', tone: 'warning', icon: 'lucide-spray-can' },
    blocked: { label: 'Blocked', tone: 'blocked', icon: 'lucide-ban' },
  },
  flag: {
    normal: { label: 'Normal', tone: 'neutral', icon: 'lucide-minus' },
    low: { label: 'Low', tone: 'warning', icon: 'lucide-arrow-down' },
    high: { label: 'High', tone: 'warning', icon: 'lucide-arrow-up' },
    critical: { label: 'Critical', tone: 'critical', icon: 'lucide-triangle-alert' },
    'critical low': { label: 'Critical low', tone: 'critical', icon: 'lucide-triangle-alert' },
    'critical high': { label: 'Critical high', tone: 'critical', icon: 'lucide-triangle-alert' },
    positive: { label: 'Positive', tone: 'danger', icon: 'lucide-circle-plus' },
    negative: { label: 'Negative', tone: 'neutral', icon: 'lucide-circle-minus' },
  },
  case: {
    probable: { label: 'Probable', tone: 'warning', icon: 'lucide-circle-help' },
    confirmed: { label: 'Confirmed', tone: 'danger', icon: 'lucide-circle-check' },
  },
  payment: {
    paid: { label: 'Paid', tone: 'success', icon: 'lucide-check' },
    unpaid: { label: 'Not paid', tone: 'warning', icon: 'lucide-wallet' },
    refused: { label: 'Refused', tone: 'danger', icon: 'lucide-circle-x' },
  },
  connection: {
    offline: { label: 'Offline', tone: 'warning', icon: 'lucide-wifi-off' },
    online: { label: 'Back online', tone: 'success', icon: 'lucide-wifi' },
  },
  exception: {
    discount: { label: 'Discount', tone: 'warning', icon: 'lucide-percent' },
    refund: { label: 'Refund', tone: 'warning', icon: 'lucide-undo-2' },
    cancelled: { label: 'Cancelled bill', tone: 'danger', icon: 'lucide-file-x' },
    cash_variance: { label: 'Cash difference', tone: 'danger', icon: 'lucide-banknote' },
    over_deposit: { label: 'Bill over deposit', tone: 'attention', icon: 'lucide-wallet' },
    over_approval: { label: 'Over TPA approval', tone: 'attention', icon: 'lucide-shield-alert' },
  },
  batch: {
    suggested: { label: 'Earliest expiry', tone: 'teal', icon: 'lucide-calendar-check' },
    near_expiry: { label: 'Expires soon', tone: 'warning', icon: 'lucide-hourglass' },
    expired: { label: 'Expired', tone: 'danger', icon: 'lucide-calendar-x' },
  },
  line: {
    ok: { label: 'OK', tone: 'success', icon: 'lucide-check' },
    refused: { label: 'Refused', tone: 'danger', icon: 'lucide-circle-x' },
  },
  lab: {
    pending: { label: 'Not started', tone: 'neutral', icon: 'lucide-clock' },
    'in progress': { label: 'In progress', tone: 'info', icon: 'lucide-pencil' },
    entered: { label: 'Waiting for approval', tone: 'attention', icon: 'lucide-hourglass' },
    approved: { label: 'Approved', tone: 'success', icon: 'lucide-circle-check' },
  },
  demo: {
    demo_data: { label: 'Demo data', tone: 'warning', icon: 'lucide-flask-conical' },
    demo_only: { label: 'Demo only', tone: 'warning', icon: 'lucide-flask-conical' },
    simulated: { label: 'Simulated', tone: 'warning', icon: 'lucide-flask-conical' },
  },
}

/** statusOf('bed', 'Cleaning') -> { label, tone, icon, classes }. Unknown -> neutral with the raw value as label. */
export function statusOf(kind, value) {
  const key = String(value ?? '').trim().toLowerCase()
  const s = (statuses[kind] || {})[key] || { label: String(value ?? '-'), tone: 'neutral', icon: 'lucide-circle' }
  return { ...s, classes: toneClasses[s.tone] }
}

// ---------------------------------------------------------------- charts and TV
// Chart colours are CSS variables too (care.css), so the trend chart follows dark mode. In SVG use
// :style="{ stroke: 'rgb(var(--bc-chart-series-1))' }" (var() is not allowed in presentation attributes).
export const chartVars = ['series-1', 'series-2', 'grid', 'axis', 'crosshair', 'band-low', 'band-low-line', 'band-critical', 'band-critical-line']

// TV board (/care/tv): always dark, read from 3-6 m, ignores the light/dark toggle. Fixed values (T-03),
// except the accent, which follows the tenant (--bc-tv-accent is set from the brand in care.css).
export const tv = {
  bg: '#060818', // Vristo dark canvas
  card: '#0E1726', // Vristo dark panel
  line: '#253B5C',
  ink: '#FFFFFF',
  'ink-2': '#BFC9D4',
  chip: '#1B2E4B',
  stale: '#F5C46B',
}

// ---------------------------------------------------------------- type
// Nunito (Vristo's face) for text. Nunito has no tabular figures and no rupee sign, so numbers that must
// line up (`tabular-nums`, which the SPA already puts on every amount, token, time and result) use
// "BC Figures" (Inter variable), and the rupee sign falls back to it inside running text.
export const fontFamily = {
  sans: ['Nunito', '"BC Figures"', '"Noto Sans Kannada"', 'ui-sans-serif', 'system-ui', '-apple-system', '"Segoe UI"', 'Roboto', 'sans-serif'],
  nunito: ['Nunito', '"BC Figures"', 'sans-serif'],
  num: ['"BC Figures"', 'Nunito', 'ui-sans-serif', 'system-ui', 'sans-serif'],
  kannada: ['"Noto Sans Kannada"', 'Nunito', '"BC Figures"', 'sans-serif'],
  mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Consolas', 'monospace'],
}

// T-01 scale, same px (the 1366 x 768 fold budget was measured with it). Titles get Nunito's heavier weights.
export const fontSize = {
  'bc-caption': ['12px', { lineHeight: '16px', letterSpacing: '0.01em' }],
  'bc-body': ['14px', { lineHeight: '20px' }],
  'bc-body-lg': ['16px', { lineHeight: '24px' }],
  'bc-title': ['18px', { lineHeight: '26px', fontWeight: '700' }],
  'bc-heading': ['22px', { lineHeight: '28px', fontWeight: '700' }],
  'bc-display': ['28px', { lineHeight: '34px', fontWeight: '800' }],
  'bc-figure': ['36px', { lineHeight: '40px', fontWeight: '700', letterSpacing: '-0.01em' }],
  'bc-tv': ['96px', { lineHeight: '1', fontWeight: '800', letterSpacing: '-0.02em' }],
}

// ---------------------------------------------------------------- space, size, radius, elevation
// frappe-ui 1.1.0 extended spacing to every 0.5 step up to 20 and every integer up to 128 (h-13, w-15 ...).
// We keep that scale so no existing class silently disappears when its preset is removed.
const fineSpacing = Object.fromEntries(
  [...Array.from({ length: 20 }, (_, i) => i + 0.5), ...Array.from({ length: 128 }, (_, i) => i + 1)].map((n) => [n, `${n * 0.25}rem`]),
)

export const spacing = {
  ...fineSpacing,
  4.5: '18px', // Vristo
  'bc-topbar': '56px', // header height (Vristo header: py-2.5 + 36 px controls)
  'bc-banner': '40px',
  'bc-gutter': '24px', // Vristo content padding (p-6)
  'bc-gutter-sm': '16px',
  'bc-section': '24px', // Vristo gap-6 between panels
  'bc-touch': '44px',
  'bc-row': '48px',
  'bc-sidebar': '260px', // Vristo sidebar
  'bc-rail': '70px', // Vristo collapsed sidebar
}

export const maxWidth = {
  'bc-content': '1440px', // content column; at 1366 the rail + gutters leave 1248 px
  'bc-form': '640px',
  'bc-phone': '480px',
}

// Vristo radii: panels, buttons and inputs 6 px (rounded-md), badges 4 px (rounded). Status pills stay pills.
export const borderRadius = {
  'bc-sm': '4px',
  'bc-md': '6px',
  'bc-lg': '6px',
  'bc-pill': '9999px',
}

export const boxShadow = {
  'bc-card': '0 1px 3px 0 rgb(0 0 0 / 0.06), 0 1px 2px -1px rgb(0 0 0 / 0.06)', // Vristo panel `shadow`, softened
  'bc-raised': '0 10px 25px -5px rgb(0 0 0 / 0.12), 0 4px 10px -4px rgb(0 0 0 / 0.08)', // dropdowns, toasts, dialogs
  'bc-focus': '0 0 0 2px rgb(var(--bc-surface)), 0 0 0 4px rgb(var(--bc-ring))', // keyboard focus, tenant colour
  'bc-sidebar': '5px 0 25px 0 rgba(94, 92, 154, 0.1)', // Vristo sidebar
  'bc-btn': '0 10px 20px -10px', // Vristo coloured button shadow; colour from shadow-primary/60 etc.
  '3xl': '0 2px 2px rgb(224 230 237 / 46%), 1px 6px 7px rgb(224 230 237 / 46%)', // Vristo
}

export const zIndex = { 'bc-banner': '29', 'bc-topbar': '30', 'bc-overlay': '45', 'bc-sidebar': '50', 'bc-dialog': '55', 'bc-toast': '60' }

// ---------------------------------------------------------------- colours
const bc = {
  // T-01 names, now variables (light and dark). Kept so ~2,000 existing class uses restyle in one step.
  page: v('canvas'),
  card: v('surface'),
  subtle: v('subtle'),
  line: v('line'),
  'line-strong': v('line-strong'),
  ink: v('ink'),
  'ink-2': v('ink-muted'),
  'ink-3': v('ink-faint'),
  'ink-disabled': v('ink-disabled'),
  brand: v('brand'),
  'brand-ink': v('brand-fg'),
  'brand-tint': v('brand-light'),
  'brand-strong': v('brand-strong'),
}
for (const t of TONES) for (const p of PARTS) bc[`${t}-${p}`] = v(`${t}-${p}`)
for (const c of chartVars) bc[`chart-${c}`] = v(`chart-${c}`)
for (const [k, hex] of Object.entries(tv)) bc[`tv-${k}`] = hex
bc['tv-accent'] = v('tv-accent')

export const colors = {
  // ---- Vristo palette. `primary` is the TENANT colour; `secondary` is the tenant accent. ----
  primary: { DEFAULT: v('brand'), fg: v('brand-fg'), light: v('brand-light'), 'dark-light': 'rgb(var(--bc-brand) / 0.15)', strong: v('brand-strong') },
  secondary: { DEFAULT: v('accent'), fg: v('accent-fg'), light: 'rgb(var(--bc-accent) / 0.12)', 'dark-light': 'rgb(var(--bc-accent) / 0.15)' },
  // Status colours are product colours, never tenant colours. DEFAULT is the readable ink, `bg`/`light` the tint.
  success: { DEFAULT: v('success-ink'), solid: v('success-dot'), bg: v('success-bg'), light: v('success-bg'), 'dark-light': v('success-bg') },
  danger: { DEFAULT: v('danger-ink'), solid: v('danger-dot'), bg: v('danger-bg'), light: v('danger-bg'), 'dark-light': v('danger-bg') },
  warning: { DEFAULT: v('warning-ink'), solid: v('warning-dot'), bg: v('warning-bg'), light: v('warning-bg'), 'dark-light': v('warning-bg') },
  info: { DEFAULT: v('info-ink'), solid: v('info-dot'), bg: v('info-bg'), light: v('info-bg'), 'dark-light': v('info-bg') },
  dark: { DEFAULT: '#3b3f5c', light: '#eaeaec', 'dark-light': 'rgba(59,63,92,.15)' },
  black: { DEFAULT: '#0e1726', light: '#e3e4eb', 'dark-light': 'rgba(14,23,38,.15)' },
  white: { DEFAULT: '#ffffff', light: '#e0e6ed', dark: '#888ea8' },
  // ---- Benchpress semantic tokens (same names as the platform UI) ----
  canvas: v('canvas'),
  surface: v('surface'),
  subtle: v('subtle'),
  line: { DEFAULT: v('line'), strong: v('line-strong') },
  ink: { DEFAULT: v('ink'), muted: v('ink-muted'), faint: v('ink-faint'), disabled: v('ink-disabled') },
  backdrop: v('backdrop'),
  brand: { DEFAULT: v('brand'), fg: v('brand-fg'), text: v('brand-text'), light: v('brand-light'), strong: v('brand-strong') },
  accent: { DEFAULT: v('accent'), fg: v('accent-fg'), text: v('accent-text') },
  ring: v('ring'),
  warn: { DEFAULT: v('warning-ink'), bg: v('warning-bg') }, // Benchpress alias
  bc,
}

// Text in the tenant colour must always read: `text-primary`, `text-brand`, `text-bc-brand` resolve to the
// derived `brand-text` (>= 4.5:1), while bg-/border-/ring- keep the fill. Tailwind's textColor wins over colors.
const textColor = {
  primary: { DEFAULT: v('brand-text'), fg: v('brand-fg'), strong: v('brand-strong') },
  brand: { DEFAULT: v('brand-text'), fg: v('brand-fg'), text: v('brand-text'), strong: v('brand-strong') },
  secondary: { DEFAULT: v('accent-text'), fg: v('accent-fg') },
  bc: { ...bc, brand: v('brand-text') },
}

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  // Phones keep :hover after a tap; only devices that can point get hover styles (kept from frappe-ui).
  future: { hoverOnlyWhenSupported: true },
  theme: {
    container: { center: true },
    extend: {
      colors,
      textColor,
      fontFamily,
      fontSize,
      spacing,
      maxWidth,
      borderRadius,
      boxShadow,
      zIndex,
      keyframes: {
        'bc-in': { from: { opacity: '0', transform: 'translateY(4px)' }, to: { opacity: '1', transform: 'none' } },
        'bc-pulse': { '0%,100%': { opacity: '1' }, '50%': { opacity: '.45' } },
      },
      animation: { 'bc-in': 'bc-in .15s ease-out', 'bc-pulse': 'bc-pulse 1.4s ease-in-out infinite' },
    },
  },
}
