// Branding and theme (design/reskin/tokens.md §4.3, §5, §8).
//
// Branding: boot.branding (the Scheduler Branding record; the public subset for guests) is applied ONCE before the
// app mounts: tenant CSS variables for light and dark (brand.js derives every shade so any customer colour stays
// readable), the favicon, document.title. The same record drives the host app and the booking pages.
//
// Theme: Light by default; Dark or System is the user's own choice, remembered per USER in this browser
// (localStorage `sched-theme:<user>`; index.html has the matching no-flash line).
import { reactive } from 'vue'
import { __ } from '@/i18n'
import { boot } from '../boot'
import { applyBranding, applyTheme, initialsOf, logoOf, markOf, shortNameOf, type ThemeMode } from '../design/brand.js'

// Defaults for any key the record leaves empty: the product name and the Vristo colours (brand.js would say "Care").
const DEFAULTS = {
  organisation_name: 'Benchpress Scheduler',
  short_name: '',
  logo: '',
  logo_dark: '',
  favicon: '',
  primary_color: '#0F766E',
  accent_color: '',
}

/** The Benchpress Scheduler icon: the mark of a workspace that has no branding of its own. */
export const PRODUCT_MARK = '/assets/benchpress_scheduler/images/benchpress-scheduler.svg'

const LEGACY_ACCENT = '#805DCA'
const HEX6 = /^#[0-9a-fA-F]{6}$/

/**
 * The accent that is actually used. An empty accent, or the old built-in purple (the install default, which nobody
 * chose), follows the primary as a lighter tint, so a page never shows two competing colours.
 */
export function effectiveAccent(b: { primary_color?: string; accent_color?: string }): string {
  const a = String(b.accent_color || '').toUpperCase()
  const p = String(b.primary_color || '')
  if (a && a !== LEGACY_ACCENT && HEX6.test(a)) return a
  if (!HEX6.test(p)) return a || p
  const n = parseInt(p.slice(1), 16)
  const mix = (c: number) => Math.round(c + (255 - c) * 0.3)
  const out = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map(mix)
  return '#' + out.map((c) => c.toString(16).padStart(2, '0')).join('').toUpperCase()
}

function filled(b: Record<string, any>) {
  return Object.fromEntries(Object.entries(b || {}).filter(([, v]) => v !== null && v !== undefined && v !== ''))
}

export const brand = reactive({ ...DEFAULTS, ...filled(boot.branding) })

const THEME_PREFIX = 'sched-theme:'
function themeKey(): string {
  return THEME_PREFIX + (boot.user || 'Guest')
}
/** Signed-out invitees follow the device scheme (the Branding dark logo is for them); not inside an embed. */
function defaultTheme(): ThemeMode {
  const guest = (boot.user || 'Guest') === 'Guest'
  const embed = boot.embed === true || /^\/book\/e\//.test(window.location.pathname)
  return guest && !embed ? 'system' : 'light'
}
function readTheme(): ThemeMode {
  try {
    const v = window.localStorage.getItem(themeKey())
    return v === 'light' || v === 'dark' || v === 'system' ? v : defaultTheme()
  } catch {
    return defaultTheme()
  }
}

export const theme = reactive({ mode: readTheme() as ThemeMode, dark: false })

/** Apply branding + the stored theme. Call once in main.ts before mounting. */
export function installBranding(): void {
  {
    const b = { ...DEFAULTS, ...filled(boot.branding) }
    applyBranding({ ...b, accent_color: effectiveAccent(b) })
  }
  theme.dark = applyTheme(theme.mode, { remember: false })
  try {
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
      if (theme.mode === 'system') theme.dark = applyTheme('system', { remember: false })
    })
  } catch {
    // old browser: System just follows the OS at load
  }
}

/** Re-apply after the branding record is saved (the Branding screen calls this with the saved record). */
export function updateBranding(next: Partial<typeof DEFAULTS>): void {
  Object.assign(brand, DEFAULTS, filled(next))
  applyBranding({ ...brand, accent_color: effectiveAccent(brand) })
  document.title = pageTitleFor('')
}

export function setTheme(mode: ThemeMode): void {
  theme.mode = mode
  theme.dark = applyTheme(mode, { remember: false })
  try {
    window.localStorage.setItem(themeKey(), mode)
  } catch {
    // storage blocked: the choice lasts for this page only
  }
}

/** Header button: flip light <-> dark (System is in the user menu). */
export function toggleTheme(): void {
  setTheme(theme.dark ? 'light' : 'dark')
}

export function orgName(): string {
  return brand.organisation_name || DEFAULTS.organisation_name
}
/** Sidebar head and browser tab suffix: short_name, else organisation_name. */
export function shortName(): string {
  return shortNameOf(brand)
}
/** The square mark (= favicon). '' -> draw initials on the brand fill. */
export function markUrl(): string {
  const own = markOf(brand)
  if (own) return own
  // A workspace that has set nothing of its own shows the product icon; one with a name or logo keeps its initials.
  return !brand.logo && brand.organisation_name === DEFAULTS.organisation_name ? PRODUCT_MARK : ''
}
export function markInitials(): string {
  return initialsOf(orgName())
}
/** Full logo for the current theme. */
export function logoUrl(): string {
  return logoOf(brand, theme.dark)
}
/** "<page> - <short name>" for document.title. */
export function pageTitleFor(page: string): string {
  return page ? `${page} - ${shortName()}` : shortName() || __('Benchpress Scheduler')
}
