// Branding and theme (design/reskin/tokens.md §4.3, §5, §8).
//
// Branding: boot.branding (the Scheduler Branding record; the public subset for guests) is applied ONCE before the
// app mounts: tenant CSS variables for light and dark (brand.js derives every shade from the one tenant colour, so any
// customer colour stays readable; the stored accent_color drives nothing), the favicon, document.title. The same
// record drives the host app and the booking pages.
//
// Theme: Dark by default (owner, 12 Dec 2026), for signed-in people and for invitees on the booking pages; Light or
// System is the person's own choice, remembered per USER in this browser (localStorage `sched-theme:<user>`; index.html
// has the matching no-flash line). An embed stays Light: it sits on the customer's own page.
import { reactive } from 'vue'
import { __ } from '@/i18n'
import { boot } from '../boot'
import { applyBranding, applyTheme, initialsOf, logoOf, markOf, shortNameOf, type ThemeMode } from '../design/brand.js'
import brandDefaults from '../../../benchpress_scheduler/design/brand-defaults.json'

// Defaults for any key the record leaves empty: the product name and the default tenant colour
// (design/brand-defaults.json, the one source of the default; DESIGN.md Exports).
const DEFAULTS = {
  organisation_name: 'Benchpress Scheduler',
  short_name: '',
  logo: '',
  logo_dark: '',
  favicon: '',
  primary_color: brandDefaults.primary_color,
  accent_color: '',
}

/** The Benchpress Scheduler icon: the mark of a workspace that has no branding of its own. */
export const PRODUCT_MARK = '/assets/benchpress_scheduler/images/benchpress-scheduler.svg'

function filled(b: Record<string, any>) {
  return Object.fromEntries(Object.entries(b || {}).filter(([, v]) => v !== null && v !== undefined && v !== ''))
}

export const brand = reactive({ ...DEFAULTS, ...filled(boot.branding) })

const THEME_PREFIX = 'sched-theme:'
function themeKey(): string {
  return THEME_PREFIX + (boot.user || 'Guest')
}
/** Dark by default everywhere (owner, 12 Dec 2026), except inside an embed: that sits on the customer's own page. */
function defaultTheme(): ThemeMode {
  // The sign-in pages (/login, /update-password, /welcome) open dark like the app (owner, 12 Dec 2026: dark by default).
  const embed = boot.embed === true || /^\/book\/e\//.test(window.location.pathname)
  return embed ? 'light' : 'dark'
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
  applyBranding({ ...DEFAULTS, ...filled(boot.branding) })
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
  applyBranding({ ...brand })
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
