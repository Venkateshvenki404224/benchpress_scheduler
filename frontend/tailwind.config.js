import forms from '@tailwindcss/forms'
import palette from 'tailwindcss/colors.js'
import defaultTheme from 'tailwindcss/defaultTheme.js'
// frappe-ui 1.1.0's lucide icon plugin, imported by path (its package `exports` map does not list it). It keeps
// every `lucide-*` icon class the screens use.
import lucide from './node_modules/frappe-ui/tailwind/lucideIconsPlugin.js'
import care from './src/design/tailwind.preset.js'
import { theme as scheduler } from './src/design/tailwind.theme.js'

// Two class sets live side by side while pages move to the new kit one at a time (plan 40 D-09, 31 D12):
// - the OLD preset (src/design/tailwind.preset.js, on top of Tailwind's default theme) still serves every page that
//   has not moved, so none of its classes may change;
// - the NEW names (src/design/tailwind.theme.js, every value a var() of src/design/tokens.css) are added beside it.
// A name both define keeps its OLD value until T-47 deletes the preset and makes the new theme the whole theme
// (`theme: scheduler`, no extend). The one exception is the `accent` colour group: no old page uses it, and the kit
// needs `bg-accent text-accent-ink` on the tenant colour now (T-09, CEO risk R2).
// `node -e "import('./tailwind.config.js').then(m => console.log(m.shared))"` lists the names that wait for T-47.
const NEW_WINS = new Set(['colors.accent'])

const isObject = (v) => v && typeof v === 'object' && !Array.isArray(v)
const shared = []

/** The new entries that do not collide with an old name, nested one level for colour groups (ink.2, warn.soft). */
function added(key, next, old, path = key) {
  if (NEW_WINS.has(path)) return next
  const out = {}
  for (const [name, value] of Object.entries(next)) {
    const before = old?.[name]
    if (before === undefined) out[name] = value
    else if (isObject(value) && isObject(before)) {
      const inner = added(key, value, before, `${path}.${name}`)
      if (Object.keys(inner).length) out[name] = inner
    } else if (JSON.stringify(before) !== JSON.stringify(value)) shared.push(`${path}.${name}`)
  }
  return out
}

const oldTheme = (key) => {
  const raw = defaultTheme[key]
  const base = typeof raw === 'function' ? raw({ colors: palette, theme: () => ({}), breakpoints: () => ({}) }) : raw
  return { ...base, ...(care.theme.extend[key] || {}) }
}

const extend = Object.fromEntries(Object.entries(scheduler).map(([key, next]) => [key, added(key, next, oldTheme(key))]))

/** Names both class sets define; they keep the old value until T-47. */
export { shared }

/** @type {import('tailwindcss').Config} */
export default {
  presets: [care],
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  // The accent pair is in the build before any page uses it, so the tenant layer can be checked in a browser (T-09).
  // T-47 removes the safelist with the preset; by then the kit uses both classes.
  safelist: ['bg-accent', 'text-accent-ink'],
  theme: { extend },
  plugins: [
    forms({ strategy: 'class' }),
    lucide,
    // Container-width variants for the guest pages: GuestShell sets bp-w2 (>= 640 px) and bp-w3 (>= 880 px) on its root from
    // the width of the page itself, so an inline embed in a wide iframe lays out like the full page (viewport breakpoints cannot).
    ({ addVariant }) => {
      addVariant('w2', ':is(.bp-w2 &)')
      addVariant('w3', ':is(.bp-w3 &)')
    },
  ],
}
