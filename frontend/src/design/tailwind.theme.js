/*
 * Benchpress Scheduler Tailwind theme (plan 40 D-17; 31 D5, section 2.4.1). Every value is a var() of a name in
 * src/design/tokens.css, the one file with literals. It REPLACES colours, fonts, font sizes, radius, shadows,
 * transition duration, property and timing, and z-index, so a stock palette class (`bg-teal-700`), `transition-all`,
 * an animated width or an off-scale duration has no utility to compile to. Tailwind's default spacing stays.
 *
 * Colours are plain var() values, so alpha modifiers (`bg-accent/10`) produce nothing: a tint is its own token
 * (`bg-accent-soft`). No @apply anywhere (31 D6).
 *
 * Use:
 *   import scheduler from './src/design/tailwind.theme.js'      // { theme } : replaces the keys below
 *   import { theme } from './src/design/tailwind.theme.js'       // the same keys, e.g. to merge during migration
 * While the old preset (tailwind.preset.js) still serves unmigrated pages (D-09), T-09 decides how the two are
 * merged. Colour names both define: `accent` (old: the tenant's second colour, --bc-accent; new: the tenant colour),
 * `ink` (old: ink, muted, faint, disabled; new: ink, 2), `line` (old: line, strong) and `warn` (old: ink, bg).
 */

const v = (name) => `var(--${name})`

export const colors = {
  transparent: 'transparent',
  current: 'currentColor',
  inherit: 'inherit',
  paper: { DEFAULT: v('color-paper'), 2: v('color-paper-2') },
  sunk: v('color-sunk'),
  line: v('color-line'),
  edge: v('color-edge'),
  ink: { DEFAULT: v('color-ink'), 2: v('color-ink-2') },
  accent: {
    DEFAULT: v('color-accent'),
    ink: v('color-accent-ink'),
    text: v('color-accent-text'),
    soft: v('color-accent-soft'),
    strong: v('color-accent-strong'),
  },
  focus: v('color-focus'),
  ramp: { 1: v('color-ramp-1'), 2: v('color-ramp-2'), 3: v('color-ramp-3'), 4: v('color-ramp-4'), 5: v('color-ramp-5') },
  ok: { DEFAULT: v('color-ok'), soft: v('color-ok-soft') },
  warn: { DEFAULT: v('color-warn'), soft: v('color-warn-soft') },
  danger: { DEFAULT: v('color-danger'), soft: v('color-danger-soft') },
}

export const fontFamily = {
  sans: [v('font-sans')],
  figures: [v('font-figures')],
  mono: [v('font-mono')],
}

// Line heights are unitless ratios; sizes come from the type scale.
export const fontSize = {
  xs: [v('text-xs'), { lineHeight: '1.35' }],
  sm: [v('text-sm'), { lineHeight: '1.45' }],
  base: [v('text-md'), { lineHeight: '1.5' }],
  md: [v('text-md'), { lineHeight: '1.5' }],
  lg: [v('text-lg'), { lineHeight: '1.4' }],
  xl: [v('text-xl'), { lineHeight: '1.3' }],
  '2xl': [v('text-2xl'), { lineHeight: '1.2' }],
}

export const borderRadius = {
  none: '0',
  DEFAULT: v('radius-control'),
  control: v('radius-control'),
  surface: v('radius-surface'),
  full: v('radius-pill'),
}

export const boxShadow = {
  none: 'none',
  1: v('shadow-1'),
  2: v('shadow-2'),
}

export const transitionDuration = {
  0: '0s',
  DEFAULT: v('dur-short'),
  micro: v('dur-micro'),
  short: v('dur-short'),
  long: v('dur-long'),
}

// No `all` and no size properties: only colour, opacity, shadow and transform animate (plan 40 D-21).
const COLOURS = 'color, background-color, border-color, text-decoration-color, fill, stroke, outline-color'
const TRANSFORM = 'transform, translate, scale, rotate'
export const transitionProperty = {
  none: 'none',
  DEFAULT: `${COLOURS}, opacity, box-shadow, ${TRANSFORM}`,
  colors: COLOURS,
  opacity: 'opacity',
  shadow: 'box-shadow',
  transform: TRANSFORM,
}

export const transitionTimingFunction = {
  DEFAULT: v('ease-out'),
  linear: 'linear',
  out: v('ease-out'),
  in: v('ease-in'),
  'in-out': v('ease-in-out'),
}

export const zIndex = {
  auto: 'auto',
  0: '0',
  base: v('z-base'),
  raised: v('z-raised'),
  dropdown: v('z-dropdown'),
  sticky: v('z-sticky'),
  'sticky-nav': v('z-sticky-nav'),
  modal: v('z-modal'),
  toast: v('z-toast'),
  tooltip: v('z-tooltip'),
}

export const theme = {
  colors,
  fontFamily,
  fontSize,
  borderRadius,
  boxShadow,
  transitionDuration,
  transitionProperty,
  transitionTimingFunction,
  zIndex,
}

/** @type {import('tailwindcss').Config} */
export default { theme }
