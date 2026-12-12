// The `lucide-*` icon classes the screens use: the same icons and classes as frappe-ui 1.1.0's lucide plugin, written
// compact (src/design/tailwind.icons.js, T56-16: the entry stylesheet blocks the booking page's first paint).
import lucide from './src/design/tailwind.icons.js'
import { theme } from './src/design/tailwind.theme.js'

// The Benchpress Scheduler theme is the whole theme (plan 40 D-17, 31 D5): colours, fonts, sizes, radius, shadows,
// durations and z-index are REPLACED by src/design/tailwind.theme.js, whose every value is a var() of
// src/design/tokens.css. A stock palette class, `transition-all` or an alpha tint has nothing to compile to.
// Tailwind's default spacing, screens and keyframes stay.

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  // Phones keep :hover after a tap; only devices that can point get hover styles.
  future: { hoverOnlyWhenSupported: true },
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
  theme,
  plugins: [
    lucide,
    // Container-width variants for the guest pages: GuestShell sets bp-w2 (>= 640 px) and bp-w3 (>= 880 px) on its root from
    // the width of the page itself, so an inline embed in a wide iframe lays out like the full page (viewport breakpoints cannot).
    ({ addVariant }) => {
      addVariant('w2', ':is(.bp-w2 &)')
      addVariant('w3', ':is(.bp-w3 &)')
    },
  ],
}
