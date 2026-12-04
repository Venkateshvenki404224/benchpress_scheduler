/**
 * Benchpress Care re-skin (R-01, updated by UX-R for the shipped contract): tenant branding and light/dark theme
 * at run time.
 *
 * Reference implementation. The SPA copies this file to app/frontend/src/design/brand.js and calls,
 * before the app mounts (main.ts):
 *
 *     import { applyBranding, initTheme } from '@/design/brand.js'
 *     applyBranding(boot.branding)     // writes <style id="bc-brand-vars"> with :root and .dark values, favicon, title
 *     initTheme()                      // light (default) | dark | system, remembered per browser
 *
 * `boot.branding` is the SHIPPED R-02 block (docs/41-api-changes.md): organisation_name, short_name, tagline,
 * organisation_name_local, logo, logo_dark, favicon, primary_color, accent_color, address, phone,
 * registration_line, print_footer. Strings are never null (empty string when unset). Read only these keys.
 *
 * The static mocks in design/reskin/mock/ use this same file, and design/reskin/tools/check-contrast.mjs
 * imports it to prove every tenant colour it derives passes WCAG 2.2 AA. The login page and the prints are
 * rendered by Frappe (Python); they need `brandPalette(primary, 'light')` and must produce the same values as
 * this file (test vectors in design/reskin/tokens.md section 4.3 and theme/brand-vectors.json; the print port is
 * app/benchpress_care/print_brand.py, R-10).
 *
 * A tenant gives ONE primary colour (and optionally an accent). Everything else is derived so that a client
 * colour that is too light or too dark can never make text unreadable:
 *   fill    the colour of solid brand surfaces (primary button, active marker, logo mark). >= 3:1 against the page.
 *   fg      text/icon on `fill`: white, or near-black when white is under 4.5:1.
 *   text    brand-coloured text and links. >= 4.5:1 against the card, the page and `subtle`.
 *   light   pale tint behind selected rows and the active nav item.
 *   strong  brand text on `light`. >= 4.5:1 against `light`.
 *   ring    keyboard focus ring. Same as `text` (>= 4.5:1, so it passes the 3:1 focus rule with margin).
 *
 * Plain ESM, no imports, no DOM access at module load: Node can import it (the contrast check does).
 */

/** Used for any key the site's record leaves empty: our product name and Vristo's own colours. */
export const DEFAULT_BRANDING = {
  organisation_name: 'Benchpress Scheduler',
  short_name: '',
  logo: '',
  logo_dark: '',
  favicon: '',
  primary_color: '#0F766E', // Vristo primary
  accent_color: '#3D9C94', // Vristo secondary
}

// Surfaces the derived colours are checked against (same values as theme/care.css).
export const SURFACES = {
  light: { canvas: '#FAFAFA', surface: '#FFFFFF', subtle: '#F6F8FA', ink: '#0E1726' },
  dark: { canvas: '#060818', surface: '#0E1726', subtle: '#1A2941', ink: '#E0E6ED' },
}

// ------------------------------------------------------------------ colour maths (sRGB, WCAG 2.2)
export function hexToRgb(hex) {
  let h = String(hex || '').trim().replace(/^#/, '')
  if (h.length === 3) h = h.split('').map((c) => c + c).join('')
  if (!/^[0-9a-fA-F]{6}$/.test(h)) return null
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16))
}

export function rgbToHex([r, g, b]) {
  return '#' + [r, g, b].map((v) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join('').toUpperCase()
}

/** Mix a toward b: t = 0 gives a, t = 1 gives b. */
export function mix(a, b, t) {
  const x = hexToRgb(a)
  const y = hexToRgb(b)
  return rgbToHex(x.map((v, i) => v + (y[i] - v) * t))
}

export function luminance(hex) {
  const [r, g, b] = hexToRgb(hex).map((v) => {
    const c = v / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

export function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((p, q) => q - p)
  return (hi + 0.05) / (lo + 0.05)
}

/** Move `hex` toward `target` in 2 % steps until it reaches `min`:1 against `bg`. */
export function toward(hex, target, bg, min) {
  for (let i = 0; i <= 50; i++) {
    const c = mix(hex, target, i / 50)
    if (contrast(c, bg) >= min) return c
  }
  return target
}

/** Space-separated "r g b" for a CSS variable used as rgb(var(--x) / <alpha>). */
export function triplet(hex) {
  return hexToRgb(hex).join(' ')
}

// ------------------------------------------------------------------ derivation
/**
 * Derived palette for one tenant colour in one mode. Deterministic; no randomness, no DOM.
 * brandPalette('#0F6E64', 'light') -> { fill, fg, text, light, strong, ring }
 */
export function brandPalette(primary, mode = 'light') {
  const base = hexToRgb(primary) ? rgbToHex(hexToRgb(primary)) : DEFAULT_BRANDING.primary_color
  const s = SURFACES[mode]
  const outward = mode === 'light' ? '#000000' : '#FFFFFF' // direction that adds contrast against the surface

  // fill: visible as a shape on the page (WCAG 1.4.11, 3:1)
  let fill = contrast(base, s.canvas) >= 3 ? base : toward(base, outward, s.canvas, 3)
  // fg on fill: white if it reads, else near-black; if neither reaches 4.5, darken the fill until white does
  let fg = '#FFFFFF'
  if (contrast('#FFFFFF', fill) < 4.5) {
    if (contrast('#0E1726', fill) >= 4.5) fg = '#0E1726'
    else fill = toward(fill, '#000000', '#FFFFFF', 4.5)
  }
  // text: checked against `subtle`, the background closest to text colour in both modes (table heads, hover rows)
  const text = toward(base, outward, s.subtle, 4.5)
  const light = mode === 'light' ? mix(base, '#FFFFFF', 0.9) : mix(base, s.surface, 0.8)
  let strong = toward(base, outward, light, 4.5)
  if (contrast(strong, s.surface) < 4.5) strong = toward(strong, outward, s.surface, 4.5)
  return { fill, fg, text, light, strong, ring: text }
}

/** CSS text with the tenant variables for both modes. */
export function brandCss(branding = {}) {
  const b = { ...DEFAULT_BRANDING, ...stripEmpty(branding) }
  const block = (mode) => {
    const p = brandPalette(b.primary_color, mode)
    const a = brandPalette(b.accent_color || b.primary_color, mode)
    return [
      `--bc-brand: ${triplet(p.fill)};`,
      `--bc-brand-fg: ${triplet(p.fg)};`,
      `--bc-brand-text: ${triplet(p.text)};`,
      `--bc-brand-light: ${triplet(p.light)};`,
      `--bc-brand-strong: ${triplet(p.strong)};`,
      `--bc-ring: ${triplet(p.ring)};`,
      `--bc-accent: ${triplet(a.fill)};`,
      `--bc-accent-fg: ${triplet(a.fg)};`,
      `--bc-accent-text: ${triplet(a.text)};`,
    ].join(' ')
  }
  return `:root { ${block('light')} }\n.dark { ${block('dark')} }`
}

function stripEmpty(o) {
  return Object.fromEntries(Object.entries(o || {}).filter(([, v]) => v !== null && v !== undefined && v !== ''))
}

/** Two-letter mark used when a tenant has no favicon ("Sanjeevini Hospital" -> "SH"). */
export function initialsOf(name) {
  const words = String(name || '').replace(/[^\p{L}\p{N} ]/gu, ' ').split(/\s+/).filter(Boolean)
  return ((words[0]?.[0] || '') + (words.length > 1 ? words[words.length - 1][0] : '')).toUpperCase() || 'BC'
}

/** Name for the sidebar head and the browser tab: short_name, else organisation_name. */
export function shortNameOf(b) {
  return (b && (b.short_name || b.organisation_name)) || DEFAULT_BRANDING.organisation_name
}

/** The square mark: there is no `mark` key in the shipped record; the favicon IS the mark (CR-1). '' = use initials. */
export function markOf(b) {
  return (b && b.favicon) || ''
}

/** Logo for the current mode: `logo_dark || logo` in dark, `logo` in light. '' = no logo (show the name). */
export function logoOf(b, dark = false) {
  return (b && ((dark && b.logo_dark) || b.logo)) || ''
}

/**
 * Display label of a branch {company, label, abbr} (R-03). On a chain the Company name carries the organisation
 * name ("Karavali Health - Surathkal"), so the switcher shows what is left ("Surathkal"); the full `label` stays
 * the accessible name and the title. Never shows `company` or `abbr` on its own.
 */
export function branchLabel(branch, organisationName = '') {
  const full = String((branch && (branch.label || branch.company)) || '')
  const org = String(organisationName || '').trim()
  if (org && full.toLowerCase().startsWith(org.toLowerCase())) {
    const rest = full.slice(org.length).replace(/^[\s\-–—·,:|/]+/, '').trim()
    if (rest) return rest
  }
  return full
}

// ------------------------------------------------------------------ DOM (browser only)
/**
 * Apply a tenant's branding to the page: CSS variables for light and dark, favicon, and
 * `document.documentElement.dataset.brand` (for tests). Returns the merged branding object.
 * Safe to call again (a second call replaces the first).
 */
export function applyBranding(branding = {}, doc = globalThis.document) {
  const b = { ...DEFAULT_BRANDING, ...stripEmpty(branding) }
  if (!doc) return b
  let tag = doc.getElementById('bc-brand-vars')
  if (!tag) {
    tag = doc.createElement('style')
    tag.id = 'bc-brand-vars'
    doc.head.appendChild(tag)
  }
  tag.textContent = brandCss(b)
  if (b.favicon) {
    let icon = doc.querySelector('link[rel="icon"]')
    if (!icon) {
      icon = doc.createElement('link')
      icon.rel = 'icon'
      doc.head.appendChild(icon)
    }
    icon.href = b.favicon
  }
  doc.documentElement.dataset.brand = shortNameOf(b)
  return b
}

export const THEME_KEY = 'bc-theme' // per-browser convenience only (the counter PC is shared; no server state)

/** 'light' | 'dark' | 'system' from storage (try/catch: storage can be blocked). Default Light (CEO CR-9):
 *  a counter PC or a demo laptop set to a dark OS theme must not open in dark for everyone. */
export function storedTheme() {
  try {
    const v = globalThis.localStorage?.getItem(THEME_KEY)
    return v === 'light' || v === 'dark' || v === 'system' ? v : 'light'
  } catch {
    return 'light'
  }
}

/** Set the theme. 'system' follows the OS. Returns true when the page is now dark. */
export function applyTheme(mode = storedTheme(), { remember = true, doc = globalThis.document } = {}) {
  if (remember) {
    try {
      globalThis.localStorage?.setItem(THEME_KEY, mode)
    } catch {
      // storage blocked: the choice lasts for this page only
    }
  }
  const dark = mode === 'dark' || (mode === 'system' && !!globalThis.matchMedia?.('(prefers-color-scheme: dark)').matches)
  if (doc) {
    doc.documentElement.classList.toggle('dark', dark)
    doc.documentElement.style.colorScheme = dark ? 'dark' : 'light'
  }
  return dark
}

/** Apply the stored theme and follow OS changes while the choice is 'system'. */
export function initTheme() {
  applyTheme(storedTheme(), { remember: false })
  globalThis.matchMedia?.('(prefers-color-scheme: dark)').addEventListener?.('change', () => {
    if (storedTheme() === 'system') applyTheme('system', { remember: false })
  })
}
