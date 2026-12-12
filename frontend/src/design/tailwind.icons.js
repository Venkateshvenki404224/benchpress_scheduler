// The `lucide-<name>` icon classes, compact (T56-16, gate 28). Same classes, same look and the same icons as frappe-ui
// 1.1.0's lucide plugin (frappe-ui/tailwind/iconPackPlugin.js, stroke 1.5, a currentColor square masked by the icon,
// `size-*` and `text-*` to size and tint, never on an <svg>), but much smaller CSS: that plugin wrote each icon's SVG
// twice per class (-webkit-mask-image and mask-image), percent-encoded every space and quote, and kept the licence
// comment, the class and the 24 px size inside every data URI, about 1.6 KB per icon and 147 KB of the 206 KB entry
// stylesheet that blocks the first paint of the booking page. Here:
//   - one shared rule for every icon class (display, size, colour, mask settings), in the base layer, so utilities
//     (`size-4`, `hidden`, `inline-block`) still win as before;
//   - per icon only `--bp-icon: url("data:image/svg+xml,...")`, the SVG written once, with single quotes and only
//     `%`, `#`, `<` and `>` encoded (https://www.w3.org/TR/css-values-4/#urls; data URIs need no other escaping
//     inside a quoted url());
//   - the root <svg> keeps xmlns, viewBox and the stroke attributes; its class, width and height go (the mask is
//     sized by mask-size: contain).
// A class whose icon does not exist masks everything (transparent), so it shows nothing, as before.
// Tailwind's JIT still emits only the icons the screens use.
// CSS: mask-image and -webkit-mask-image (https://www.caniuse.com/css-masks), custom properties
// (https://www.caniuse.com/css-variables).
// Licence: lucide-static 1.72.0, ISC (parts MIT, from Feather); the full text is in src/design/icons/LICENSE-lucide.txt
// and its notice is kept as a /*! */ comment in base.css.
import fs from 'node:fs'
import path from 'node:path'
import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'
import plugin from 'tailwindcss/plugin'

// lucide-static comes with frappe-ui (its dependency): resolve it the way frappe-ui does, from frappe-ui's own folder.
const here = path.dirname(fileURLToPath(import.meta.url))
const fromFrappeUi = createRequire(path.join(here, '../../node_modules/frappe-ui/tailwind/lucideIconsPlugin.js'))
export const ICONS_DIR = path.join(path.dirname(fromFrappeUi.resolve('lucide-static/package.json')), 'icons')
export const STROKE_WIDTH = 1.5

/** The icon's SVG, compact: no comment, no class/width/height on the root, stroke 1.5, single quotes, one line. */
export function compactSvg(svg) {
  return svg
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<svg\b[^>]*>/, (tag) => tag.replace(/\s(?:class|width|height)="[^"]*"/g, ''))
    .replace(/stroke-width="[^"]+"/g, `stroke-width="${STROKE_WIDTH}"`)
    .replace(/\s+/g, ' ')
    .replace(/\s*(\/?>)\s*/g, '$1')
    .replace(/>\s+</g, '><')
    .trim()
    .replace(/"/g, "'")
}

/** A data URI for use inside url("..."): only the characters that must be encoded are. */
export function svgDataUri(svg) {
  return 'data:image/svg+xml,' + compactSvg(svg).replace(/[%#<>]/g, (c) => '%' + c.charCodeAt(0).toString(16).toUpperCase())
}

const cache = new Map()
function uriFor(name) {
  if (cache.has(name)) return cache.get(name)
  const file = path.join(ICONS_DIR, `${name}.svg`)
  const uri = /^[a-z0-9-]+$/.test(name) && fs.existsSync(file) ? svgDataUri(fs.readFileSync(file, 'utf8')) : null
  cache.set(name, uri)
  return uri
}

export const ICON_BASE = {
  display: 'block',
  width: '1em',
  height: '1em',
  'background-color': 'currentColor',
  '-webkit-mask-image': 'var(--bp-icon, linear-gradient(transparent, transparent))',
  'mask-image': 'var(--bp-icon, linear-gradient(transparent, transparent))',
  '-webkit-mask-repeat': 'no-repeat',
  'mask-repeat': 'no-repeat',
  '-webkit-mask-position': 'center',
  'mask-position': 'center',
  '-webkit-mask-size': 'contain',
  'mask-size': 'contain',
  'flex-shrink': '0',
}

export default plugin(({ addBase, matchComponents }) => {
  let names = []
  try {
    names = fs.readdirSync(ICONS_DIR).filter((f) => f.endsWith('.svg')).map((f) => f.slice(0, -4))
  } catch {
    names = []
  }
  // Any class that starts with "lucide-" (first or later in the class list); not the <svg> of lucide-vue-next.
  addBase({ ':is([class^="lucide-"], [class*=" lucide-"]):where(:not(svg))': ICON_BASE })
  matchComponents(
    {
      lucide: (name) => {
        const uri = uriFor(name)
        return uri ? { '&:where(:not(svg))': { '--bp-icon': `url("${uri}")` } } : {}
      },
    },
    { values: Object.fromEntries(names.map((n) => [n, n])), type: 'any' },
  )
})
