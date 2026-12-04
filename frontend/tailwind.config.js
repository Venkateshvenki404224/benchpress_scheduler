import forms from '@tailwindcss/forms'
// frappe-ui 1.1.0's lucide icon plugin, imported by path (its package `exports` map does not list it). It keeps
// every `lucide-*` icon class the screens use.
import lucide from './node_modules/frappe-ui/tailwind/lucideIconsPlugin.js'
import care from './src/design/tailwind.preset.js'

// The Vristo / Benchpress preset replaces frappe-ui's own preset: frappe-ui stays a JavaScript library (data layer,
// call, vFocus, the Vite plugin); its Tailwind preset, style.css and visual components are not used.
// src/design/tailwind.preset.js is a verbatim copy of benchpress-care/design/reskin/theme/tailwind.preset.js:
// re-copy it when the designer changes it, never edit it here.

/** @type {import('tailwindcss').Config} */
export default {
  presets: [care],
  content: ['./index.html', './src/**/*.{vue,js,ts,jsx,tsx}'],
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
