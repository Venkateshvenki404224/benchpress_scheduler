// tokens.css is the contract between the design system, the tenant layer and every page (plan 40 section 2.3).
import { describe, expect, it } from 'vitest'
import { brandVars, oklchToHex, parseOklch, SURFACES } from '../brand.js'
import scheduler, { theme } from '../tailwind.theme.js'
import defaults from '../../../../benchpress_scheduler/design/brand-defaults.json'
import swatches from '../../../../benchpress_scheduler/design/swatches.json'

// vitest runs with CSS handling off, which turns a `?raw` CSS import into '' ; read the files from disk instead.
type Fs = { readFileSync(path: URL, encoding: 'utf8'): string }
const fs = (globalThis as unknown as { process: { getBuiltinModule(id: 'node:fs'): Fs } }).process.getBuiltinModule('node:fs')
const read = (rel: string) => fs.readFileSync(new URL(rel, import.meta.url), 'utf8')
const tokensCss = read('../tokens.css')
const baseCss = read('../base.css')
const designMd = read('../../../../DESIGN.md')
const indexHtml = read('../../../index.html')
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
const dark_ = dark

// Plan 40 section 2.3. Colours and elevation change with the mode, so they are written in both blocks; the rest is
// mode-free and lives in :root, which also matches <html class="dark">.
const PER_MODE = [
  'paper', 'paper-2', 'sunk', 'line', 'edge', 'ink', 'ink-2',
  'accent', 'accent-ink', 'accent-text', 'accent-soft', 'accent-strong', 'focus',
  'ramp-1', 'ramp-2', 'ramp-3', 'ramp-4', 'ramp-5',
  'ok', 'ok-soft', 'warn', 'warn-soft', 'danger', 'danger-soft',
].map((n) => `--color-${n}`).concat(['--shadow-1', '--shadow-2'])
const MODE_FREE = [
  '--font-sans', '--font-mono',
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

// Gate 10 (plan 40): app/DESIGN.md is the locked source; tokens.css must carry exactly its values. Colour and shadow
// rows read | `--name` | `light` | `dark` | ... |; mode-free tokens are `--name: value` code spans; a bare `--name`
// code span (aliases, motion names) must exist.
describe('tokens.css equals app/DESIGN.md', () => {
  const rows = [...designMd.matchAll(/^\| `(--[\w-]+)` \| `([^`]+)` \| `([^`]+)` \|/gm)]
  const spans = [...designMd.matchAll(/`(--[\w-]+): ([^`]+)`/g)]
  const names = [...designMd.matchAll(/`(--[\w-]+)`/g)].map((m) => m[1])

  it('DESIGN.md names the full token set', () => {
    expect(rows.length).toBeGreaterThanOrEqual(26)
    expect(spans.length).toBeGreaterThanOrEqual(30)
  })

  it('every colour and shadow row has the same light and dark value in tokens.css', () => {
    for (const [, n, light, dark] of rows) {
      expect(root[n], `:root ${n}`).toBe(light)
      expect(dark_[n], `.dark ${n}`).toBe(dark)
    }
  })

  it('every mode-free token has the same value in :root', () => {
    for (const [, n, value] of spans) expect(root[n], n).toBe(value.trim())
  })

  it('every other token DESIGN.md names exists, and --font-figures is gone', () => {
    // DESIGN.md says "No `--font-figures`": the one name it mentions only to rule out
    for (const n of names.filter((x) => x !== '--font-figures')) expect(n in root || n in dark_, n).toBe(true)
    expect(root).not.toHaveProperty(['--font-figures'])
    expect(tokensCss).not.toMatch(/--font-figures/)
  })
})

describe('fonts', () => {
  const faces = [...tokensCss.matchAll(/@font-face\s*\{([^}]*)\}/g)].map((m) => m[1])
  const families = new Set(faces.map((f) => /font-family:\s*"([^"]+)"/.exec(f)![1]))

  it('one family from woff2 files, font-display swap, weights 400, 500 and 600, plus its metric fallback', () => {
    expect([...families].sort()).toEqual(['IBM Plex Sans', 'IBM Plex Sans Fallback'])
    const plex = faces.filter((f) => f.includes('"IBM Plex Sans";'))
    expect(new Set(plex.map((f) => /font-weight:\s*(\d+)/.exec(f)![1]))).toEqual(new Set(['400', '500', '600']))
    for (const f of plex) {
      expect(f).toMatch(/font-display:\s*swap/)
      expect(f).toMatch(/src:\s*url\("\/assets\/benchpress_scheduler\/fonts\/IBMPlexSans-[\w-]+\.woff2"\) format\("woff2"\)/)
    }
    const fallback = faces.find((f) => f.includes('"IBM Plex Sans Fallback"'))!
    expect(fallback).toMatch(/src:\s*local\(/)
    expect(fallback).not.toMatch(/url\(/)
    for (const d of ['size-adjust', 'ascent-override', 'descent-override', 'line-gap-override']) expect(fallback, d).toMatch(new RegExp(`${d}:\\s*[\\d.]+%`))
    expect(root['--font-sans'].startsWith('"IBM Plex Sans", "IBM Plex Sans Fallback",')).toBe(true)
  })

  it('every face file exists with its OFL text, and index.html preloads the Latin1 files', () => {
    const dir = '../../../../benchpress_scheduler/public/fonts/'
    for (const m of tokensCss.matchAll(/\/assets\/benchpress_scheduler\/fonts\/([\w-]+\.woff2)/g)) expect(fs.readFileSync(new URL(dir + m[1], import.meta.url), 'utf8').length, m[1]).toBeGreaterThan(1000)
    expect(read(dir + 'OFL-IBMPlexSans.txt')).toMatch(/Reserved Font Name "Plex"[\s\S]*SIL OPEN FONT LICENSE Version 1\.1/)
    const preloads = [...indexHtml.matchAll(/<link rel="preload" as="font" type="font\/woff2" crossorigin href="([^"]+)"/g)].map((m) => m[1])
    expect(preloads.sort()).toEqual(['Medium', 'Regular', 'SemiBold'].map((w) => `/assets/benchpress_scheduler/fonts/IBMPlexSans-${w}-Latin1.woff2`).sort())
    for (const p of preloads) expect(tokensCss, p).toContain(`url("${p}")`)
  })

  it('index.html sets the page language from the server and the paper theme colours', () => {
    expect(indexHtml).toContain(`<html lang="{{ lang or 'en' }}">`)
    expect(indexHtml).toContain(`<meta name="theme-color" media="(prefers-color-scheme: light)" content="${SURFACES.light.paper}" />`)
    expect(indexHtml).toContain(`<meta name="theme-color" media="(prefers-color-scheme: dark)" content="${SURFACES.dark.paper}" />`)
  })
})

describe('design data files', () => {
  it('brand-defaults.json gives the default primary and accent as #RRGGBB, not the old #0F766E', () => {
    expect(defaults.primary_color).toMatch(/^#[0-9A-F]{6}$/)
    expect(defaults.accent_color).toMatch(/^#[0-9A-F]{6}$/)
    expect(defaults.primary_color).not.toBe('#0F766E')
    // DESIGN.md Exports
    expect([defaults.primary_color, defaults.accent_color, defaults.on_fill]).toEqual(['#067764', '#479E8A', '#F8FDFC'])
  })

  it('brand-defaults.json surfaces equal tokens.css paper, paper-2, sunk and ink after OKLCH to sRGB conversion', () => {
    for (const [mode, b] of [['light', root], ['dark', dark]] as const) {
      const s = (defaults.surfaces as Record<string, Record<string, string>>)[mode]
      expect(Object.keys(s).sort()).toEqual(['ink', 'paper', 'paper-2', 'sunk'])
      for (const n of ['paper', 'paper-2', 'sunk', 'ink']) expect(oklchToHex(parseOklch(b[`--color-${n}`])!), `${mode} ${n}`).toBe(s[n])
    }
    // brand.js measures against exactly these values, not the old Care constants
    expect(SURFACES).toEqual(defaults.surfaces)
    expect(JSON.stringify(SURFACES)).not.toMatch(/#FAFAFA|#FFFFFF|#0E1726|#060818/i)
  })

  it('accent-ink (text on the fill) equals brand-defaults.json on_fill', () => {
    for (const b of [root, dark]) expect(oklchToHex(parseOklch(b['--color-accent-ink'])!)).toBe(defaults.on_fill)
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
