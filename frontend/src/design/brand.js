/**
 * Benchpress Scheduler tenant branding and light/dark theme at run time (plan 40 D-09, D-16, D-18; 31 D4, 2.4.3).
 *
 * main.ts (through stores/branding.ts) calls, before the app mounts:
 *     applyBranding(boot.branding)     // writes <style id="bc-brand-vars"> with :root and .dark values, favicon
 *     applyTheme(mode)                 // light (default) | dark | system
 *
 * `boot.branding` is the Scheduler Branding record (primary_color, accent_color, logo, logo_dark, favicon,
 * organisation_name, short_name). Strings are never null (empty string when unset).
 *
 * A tenant gives ONE colour. Everything else is derived by the tenant rule of app/DESIGN.md (Rulings, "Tenant
 * colour"), so a colour that is too light or too dark can never make text unreadable:
 *   fill    the accent fill (primary button, selected day and time). 3:1 against paper, paper-2 and sunk.
 *   fg      text on `fill`: the on-fill near-white when it reaches 4.5:1, else the light ink; if neither does,
 *           the fill darkens until the near-white does.
 *   text    accent text and links. 4.5:1 against paper, paper-2 and sunk. `ring` (focus) is the same colour.
 *   light   the soft tint behind selected rows: OKLCH lightness 95% (light) or 27% (dark), chroma at most 0.03 / 0.04.
 *   strong  accent text on `light` and on the grounds, 4.5:1.
 * Every candidate keeps the tenant's OKLCH hue and chroma (chroma lowered 0.002 at a time only while outside sRGB),
 * moves its lightness in 0.005 steps (darker in light, lighter in dark) and is rounded to 8-bit hex before it is
 * measured. The grounds, the inks and the defaults come from app/benchpress_scheduler/design/brand-defaults.json
 * (`surfaces`, written from DESIGN.md; a vitest checks them against tokens.css). notify/brand.py ports the same
 * rule; app/benchpress_scheduler/design/brand-vectors.json holds the shared expected values.
 *
 * Contrast is computed in sRGB, because WCAG 2.2 defines it on sRGB relative luminance
 * (https://www.w3.org/TR/WCAG22/#dfn-relative-luminance). Each final colour is then written as an OKLCH token for
 * src/design/tokens.css's names: brandVars(primary, mode) -> { '--color-accent': 'oklch(L% C H)', ... }, L and C
 * with 5 decimals, H with 3, which round-trips to the same 8-bit sRGB colour (vitest in design/__tests__).
 * brandCss() writes only these --color-* tokens; the old --bc-* layer was removed in T-47.
 *
 * Plain ESM, one JSON import, no DOM access at module load: Node can import it (the reference scripts do).
 */
import defaults from '../../../benchpress_scheduler/design/brand-defaults.json' with { type: 'json' }

/** Used for any key the site's record leaves empty: the product name and the default tenant colour. */
export const DEFAULT_BRANDING = {
  organisation_name: 'Benchpress Scheduler',
  short_name: '',
  logo: '',
  logo_dark: '',
  favicon: '',
  primary_color: defaults.primary_color,
  accent_color: defaults.accent_color,
}

/** The grounds and ink of each mode in sRGB hex (tokens.css paper, paper-2, sunk, ink). */
export const SURFACES = defaults.surfaces

/** Text on the accent fill when it reaches 4.5:1 (DESIGN.md: near-white, not pure white). */
export const ON_FILL = defaults.on_fill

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

// ------------------------------------------------------------------ derivation (DESIGN.md, Rulings, "Tenant colour")
/** A colour at OKLCH lightness `l` with hue `h`; chroma lowered 0.002 at a time only while outside sRGB; 8-bit hex. */
function oklchAt(l, c, h) {
  l = Math.max(0, Math.min(1, l))
  while (c > 0 && !inGamut({ l, c, h })) c = Math.max(0, c - 0.002)
  return oklchToHex({ l, c, h })
}

/** Move `hex`'s OKLCH lightness in 0.005 steps (dir -1 darker, +1 lighter), hue and chroma kept, until ok(hex). */
function moveUntil(hex, dir, ok) {
  if (ok(hex)) return hex
  const o = hexToOklch(hex)
  for (let i = 1; i <= 200; i++) {
    const l = o.l + dir * 0.005 * i
    const x = oklchAt(l, o.c, o.h)
    if (ok(x)) return x
    if (l <= 0 || l >= 1) break
  }
  return oklchAt(dir < 0 ? 0 : 1, 0, 0) // the lightness limit: black or white
}

/**
 * Derived palette for one tenant colour in one mode. Deterministic; no randomness, no DOM.
 * brandPalette(tenantHex, 'light') -> { fill, fg, text, light, strong, ring }, every value an 8-bit hex string.
 */
export function brandPalette(primary, mode = 'light') {
  const base = hexToRgb(primary) ? rgbToHex(hexToRgb(primary)) : DEFAULT_BRANDING.primary_color
  const s = SURFACES[mode === 'dark' ? 'dark' : 'light']
  const grounds = [s.paper, s['paper-2'], s.sunk]
  const out = mode === 'dark' ? 1 : -1 // the direction that adds contrast against the grounds
  const onAll = (min, extra = []) => (x) => [...grounds, ...extra].every((g) => contrast(x, g) >= min)

  // fill: visible as a shape on every ground (WCAG 1.4.11, 3:1)
  let fill = moveUntil(base, out, onAll(3))
  // fg on fill: the near-white if it reads, else the light ink (the amber rule); if neither, darken the fill
  let fg = ON_FILL
  if (contrast(ON_FILL, fill) < 4.5) {
    if (contrast(SURFACES.light.ink, fill) >= 4.5) fg = SURFACES.light.ink
    else fill = moveUntil(fill, -1, (x) => contrast(ON_FILL, x) >= 4.5)
  }
  const text = moveUntil(base, out, onAll(4.5))
  const o = hexToOklch(base)
  const light = mode === 'dark' ? oklchAt(0.27, Math.min(o.c, 0.04), o.h) : oklchAt(0.95, Math.min(o.c, 0.03), o.h)
  const strong = moveUntil(base, out, onAll(4.5, [light]))
  return { fill, fg, text, light, strong, ring: text }
}

// ------------------------------------------------------------------ OKLCH (CSS Color 4, D65)
// Forward matrices from CSS Color 4 sample code (https://www.w3.org/TR/css-color-4/#color-conversion-code):
// linear sRGB -> XYZ (D65) -> LMS -> OKLab. The way back uses their exact inverses, computed once below, so a
// colour written as OKLCH returns to the same sRGB value. Only used to WRITE tokens; contrast is never computed here.
const LIN_SRGB_TO_XYZ = [
  [506752 / 1228815, 87881 / 245763, 12673 / 70218],
  [87098 / 409605, 175762 / 245763, 12673 / 175545],
  [7918 / 409605, 87881 / 737289, 1001167 / 1053270],
]
const XYZ_TO_LMS = [
  [0.819022437996703, 0.3619062600528904, -0.1288737815209879],
  [0.0329836539323885, 0.9292868615863434, 0.0361446663506424],
  [0.0481771893596242, 0.2642395317527308, 0.6335478284694309],
]
const LMSG_TO_OKLAB = [
  [0.210454268309314, 0.7936177747023054, -0.0040720430116193],
  [1.9779985324311684, -2.42859224204858, 0.450593709617411],
  [0.0259040424655478, 0.7827717124575296, -0.8086757549230774],
]
/** Inverse of a 3x3 matrix (cofactors over the determinant). */
function inverse3([[a, b, c], [d, e, f], [g, h, i]]) {
  const A = e * i - f * h
  const B = -(d * i - f * g)
  const C = d * h - e * g
  const det = a * A + b * B + c * C
  return [
    [A / det, -(b * i - c * h) / det, (b * f - c * e) / det],
    [B / det, (a * i - c * g) / det, -(a * f - c * d) / det],
    [C / det, -(a * h - b * g) / det, (a * e - b * d) / det],
  ]
}
const XYZ_TO_LIN_SRGB = inverse3(LIN_SRGB_TO_XYZ)
const LMS_TO_XYZ = inverse3(XYZ_TO_LMS)
const OKLAB_TO_LMSG = inverse3(LMSG_TO_OKLAB)
const mul = (m, v) => m.map((row) => row[0] * v[0] + row[1] * v[1] + row[2] * v[2])
const toLinear = (c) => (Math.abs(c) <= 0.04045 ? c / 12.92 : Math.sign(c) * ((Math.abs(c) + 0.055) / 1.055) ** 2.4)
const toGamma = (c) => (Math.abs(c) <= 0.0031308 ? c * 12.92 : Math.sign(c) * (1.055 * Math.abs(c) ** (1 / 2.4) - 0.055))

/** '#RRGGBB' -> { l, c, h }: l in 0..1, c chroma, h hue in degrees (0 for a grey). null for a bad hex. */
export function hexToOklch(hex) {
  const rgb = hexToRgb(hex)
  if (!rgb) return null
  const lms = mul(XYZ_TO_LMS, mul(LIN_SRGB_TO_XYZ, rgb.map((v) => toLinear(v / 255)))).map(Math.cbrt)
  const [l, a, b] = mul(LMSG_TO_OKLAB, lms)
  const c = Math.sqrt(a * a + b * b)
  const h = c < 1e-7 ? 0 : ((Math.atan2(b, a) * 180) / Math.PI + 360) % 360
  return { l, c, h }
}

/** { l, c, h } -> unrounded sRGB channels 0..255 (may fall outside 0..255 when the colour is out of gamut). */
export function oklchToRgb({ l, c, h }) {
  const r = (h * Math.PI) / 180
  const lms = mul(OKLAB_TO_LMSG, [l, c * Math.cos(r), c * Math.sin(r)]).map((v) => v * v * v)
  return mul(XYZ_TO_LIN_SRGB, mul(LMS_TO_XYZ, lms)).map((v) => toGamma(v) * 255)
}

/** True when { l, c, h } is inside sRGB (with a small tolerance for rounding). */
export function inGamut(lch) {
  return oklchToRgb(lch).every((v) => v >= -0.5 && v <= 255.5)
}

/** { l, c, h } -> '#RRGGBB' (clamped into sRGB). */
export function oklchToHex(lch) {
  return rgbToHex(oklchToRgb(lch))
}

/** 'oklch(52.1% 0.09 180)' (also 0.521 for L) -> { l, c, h }; null when it is not an oklch() value. */
export function parseOklch(text) {
  const m = /^\s*oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)(?:deg)?\s*(?:\/\s*[\d.]+%?\s*)?\)\s*$/i.exec(String(text || ''))
  if (!m) return null
  return { l: m[2] ? Number(m[1]) / 100 : Number(m[1]), c: Number(m[3]), h: Number(m[4]) }
}

/** '#RRGGBB' -> 'oklch(L% C H)' with 5, 5 and 3 decimals: the precision that returns the same 8-bit colour. */
export function oklchCss(hex) {
  const o = hexToOklch(hex)
  if (!o) return ''
  const c = Number(o.c.toFixed(5))
  return `oklch(${(o.l * 100).toFixed(5)}% ${c.toFixed(5)} ${(c === 0 ? 0 : o.h).toFixed(3)})`
}

/** The chart ramp's lightness steps (OKLCH L), lowest value first. Tenant hue and chroma are kept (31 2.4.3). */
export const RAMP_STEPS = {
  light: [0.93, 0.84, 0.73, 0.61, 0.49],
  dark: [0.3, 0.4, 0.51, 0.63, 0.76],
}

/** One ramp step: the fill's hue and chroma at lightness `l`, with chroma lowered only as far as sRGB needs. */
function rampStep(base, l) {
  return oklchAt(l, base.c, base.h)
}

/**
 * The tenant colours of one mode in hex, under the new token names. Same derivation as brandPalette; the ramp adds
 * five steps for charts and the heatmap.
 */
export function brandTokens(primary, mode = 'light') {
  const p = brandPalette(primary, mode)
  const base = hexToOklch(p.fill)
  const out = {
    '--color-accent': p.fill,
    '--color-accent-ink': p.fg,
    '--color-accent-text': p.text,
    '--color-accent-soft': p.light,
    '--color-accent-strong': p.strong,
    '--color-focus': p.ring,
  }
  RAMP_STEPS[mode].forEach((l, i) => {
    out[`--color-ramp-${i + 1}`] = rampStep(base, l)
  })
  return out
}

/** brandTokens as CSS values: every colour as oklch(L% C H) (5/5/3 decimals). */
export function brandVars(primary, mode = 'light') {
  return Object.fromEntries(Object.entries(brandTokens(primary, mode)).map(([k, v]) => [k, oklchCss(v)]))
}

/** CSS text with the tenant tokens (--color-accent group and ramp) for both modes, from the one tenant colour. */
export function brandCss(branding = {}) {
  const b = { ...DEFAULT_BRANDING, ...stripEmpty(branding) }
  const block = (mode) => Object.entries(brandVars(b.primary_color, mode)).map(([k, v]) => `${k}: ${v};`).join(' ')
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
