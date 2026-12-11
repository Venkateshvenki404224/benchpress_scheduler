// tokens.css is the contract between the design system, the tenant layer and every page (plan 40 section 2.3).
import { describe, expect, it } from 'vitest'
import { brandVars, oklchToHex, parseOklch } from '../brand.js'
import scheduler, { theme } from '../tailwind.theme.js'
import defaults from '../../../../benchpress_scheduler/design/brand-defaults.json'
import swatches from '../../../../benchpress_scheduler/design/swatches.json'

// vitest runs with CSS handling off, which turns a `?raw` CSS import into '' ; read the files from disk instead.
type Fs = { readFileSync(path: URL, encoding: 'utf8'): string }
const fs = (globalThis as unknown as { process: { getBuiltinModule(id: 'node:fs'): Fs } }).process.getBuiltinModule('node:fs')
const read = (rel: string) => fs.readFileSync(new URL(rel, import.meta.url), 'utf8')
const tokensCss = read('../tokens.css')
const baseCss = read('../base.css')
const strip = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, '')
function block(selector: string): Record<string, string> {
  const m = new RegExp(`(?:^|\\n)${selector.replace('.', '\\.')}\\s*\\{([\\s\\S]*?)\\n\\}`).exec(strip(tokensCss))
  expect(m, `${selector} block`).not.toBeNull()
  const out: Record<string, string> = {}
  for (const d of m![1].matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) out[d[1]] = d[2].trim()
  return out
}
const root = block(':root')
const dark = block('.dark')

// Plan 40 section 2.3. Colours and elevation change with the mode, so they are written in both blocks; the rest is
// mode-free and lives in :root, which also matches <html class="dark">.
const PER_MODE = [
  'paper', 'paper-2', 'sunk', 'line', 'edge', 'ink', 'ink-2',
  'accent', 'accent-ink', 'accent-text', 'accent-soft', 'accent-strong', 'focus',
  'ramp-1', 'ramp-2', 'ramp-3', 'ramp-4', 'ramp-5',
  'ok', 'ok-soft', 'warn', 'warn-soft', 'danger', 'danger-soft',
].map((n) => `--color-${n}`).concat(['--shadow-1', '--shadow-2'])
const MODE_FREE = [
  '--font-sans', '--font-figures',
  '--text-xs', '--text-sm', '--text-md', '--text-lg', '--text-xl', '--text-2xl',
  '--space-xs', '--space-sm', '--space-md', '--space-lg', '--space-xl',
  '--radius-control', '--radius-surface',
  '--dur-micro', '--dur-short', '--dur-long', '--ease-out', '--ease-in-out',
  '--z-base', '--z-dropdown', '--z-modal', '--z-toast', '--z-tooltip',
]

describe('tokens.css', () => {
  it('defines every token name of plan section 2.3 in :root and .dark', () => {
    for (const n of [...PER_MODE, ...MODE_FREE]) expect(root, n).toHaveProperty([n])
    for (const n of PER_MODE) expect(dark, `.dark ${n}`).toHaveProperty([n])
  })

  it('has no scaffold placeholder left and writes every colour as oklch()', () => {
    expect(tokensCss).not.toMatch(/FILL ME/)
    for (const b of [root, dark])
      for (const [n, val] of Object.entries(b)) {
        if (!n.startsWith('--color-') || val.startsWith('var(')) continue
        expect(parseOklch(val), `${n}: ${val}`).not.toBeNull()
      }
  })

  it('keeps dark paper at 12 to 18 % lightness and the neutral hue the same in both modes', () => {
    const p = parseOklch(dark['--color-paper'])!
    expect(p.l).toBeGreaterThanOrEqual(0.12)
    expect(p.l).toBeLessThanOrEqual(0.18)
    for (const n of ['--color-paper', '--color-paper-2', '--color-sunk', '--color-line', '--color-edge', '--color-ink', '--color-ink-2'])
      expect(parseOklch(dark[n])!.h, n).toBe(parseOklch(root[n])!.h)
  })

  it('motion is 120, 220 and 420 ms only (plan 40 D-21)', () => {
    expect([root['--dur-micro'], root['--dur-short'], root['--dur-long']]).toEqual(['120ms', '220ms', '420ms'])
  })

  it('default accent equals design/brand-defaults.json after conversion', () => {
    expect(oklchToHex(parseOklch(root['--color-accent'])!)).toBe(defaults.primary_color)
  })

  it('every accent token equals what brandVars writes for the default tenant colour, in light and dark', () => {
    for (const [mode, b] of [['light', root], ['dark', dark]] as const)
      for (const [n, val] of Object.entries(brandVars(defaults.primary_color, mode))) expect(b[n], `${mode} ${n}`).toBe(val)
  })
})

describe('design data files', () => {
  it('brand-defaults.json gives the default primary and accent as #RRGGBB, not the old #0F766E', () => {
    expect(defaults.primary_color).toMatch(/^#[0-9A-F]{6}$/)
    expect(defaults.accent_color).toMatch(/^#[0-9A-F]{6}$/)
    expect(defaults.primary_color).not.toBe('#0F766E')
  })

  it('swatches.json lists every pickable colour, keeps #0F766E and the default, and has unique keys', () => {
    const branding = swatches.branding.map((s) => s.value)
    expect(branding).toContain('#0F766E')
    expect(branding).toContain(defaults.primary_color)
    for (const list of [swatches.branding, swatches.event_type]) {
      for (const s of list) expect(s.value, s.key).toMatch(/^#[0-9A-F]{6}$/)
      expect(new Set(list.map((s) => s.key)).size).toBe(list.length)
    }
  })
})

describe('base.css and tailwind.theme.js', () => {
  it('base.css has no literal colour, face or duration and keeps the focus ring and reduced motion', () => {
    const css = strip(baseCss)
    // the reduced-motion block's 0.01ms is the one allowed duration (it switches motion off)
    expect(css).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(|oklch\(|(?<![\d.])[1-9]\d*m?s\b|font-family:(?!\s*var\()/i)
    expect(css).toMatch(/:focus-visible\s*\{\s*outline: 2px solid var\(--color-focus\)/)
    expect(css).toMatch(/prefers-reduced-motion: reduce/)
  })

  it('the theme maps names to tokens only and cannot express transition-all or an alpha tint', () => {
    expect(scheduler.theme).toBe(theme)
    expect(Object.keys(theme).sort()).toEqual(
      ['borderRadius', 'boxShadow', 'colors', 'fontFamily', 'fontSize', 'transitionDuration', 'transitionProperty', 'transitionTimingFunction', 'zIndex'].sort(),
    )
    expect(theme.transitionProperty).not.toHaveProperty('all')
    expect(JSON.stringify(theme.transitionProperty)).not.toMatch(/width|height|all/)
    expect(JSON.stringify(theme)).not.toMatch(/#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(|oklch\(|<alpha-value>/i)
    // every var() the theme uses exists in tokens.css
    for (const m of JSON.stringify(theme).matchAll(/var\((--[\w-]+)\)/g)) expect(root, m[1]).toHaveProperty([m[1]])
  })
})
