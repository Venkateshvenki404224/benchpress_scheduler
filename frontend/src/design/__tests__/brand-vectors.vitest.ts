// The shared contrast vectors (plan 40 gate 12, design/brand-vectors.json) through brandVars: every tenant colour
// reaches 4.5:1 for text and 3:1 for control edges in light and dark. The check reads the OKLCH values brandVars
// writes, converted back to sRGB, because WCAG 2.2 contrast is defined on sRGB luminance
// (https://www.w3.org/TR/WCAG22/#dfn-relative-luminance).
import { describe, expect, it } from 'vitest'
import { brandCss, brandTokens, brandVars, contrast, oklchToHex, parseOklch, SURFACES } from '../brand.js'
import data from '../../../../benchpress_scheduler/design/brand-vectors.json'

type Mode = 'light' | 'dark'
const MODES: Mode[] = ['light', 'dark']
const KEYS = ['accent', 'accent-ink', 'accent-text', 'accent-soft', 'accent-strong', 'focus'] as const

/** brandVars(hex, mode) read back as sRGB hex, by short name ('accent', 'accent-ink', ...). */
function written(hex: string, mode: Mode): Record<string, string> {
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(brandVars(hex, mode))) {
    const lch = parseOklch(v)
    expect(lch, `${k} is an oklch() value`).not.toBeNull()
    out[k.replace('--color-', '')] = oklchToHex(lch!)
  }
  return out
}

describe('brand-vectors.json', () => {
  it('holds the default, #0F8C80, #F59E0B and at least five more colours', () => {
    const hexes = data.vectors.map((v) => v.hex.toUpperCase())
    expect(hexes).toContain('#0F8C80')
    expect(hexes).toContain('#F59E0B')
    expect(data.vectors[0].name).toBe('new default')
    expect(hexes.length).toBeGreaterThanOrEqual(8)
    expect(new Set(hexes).size).toBe(hexes.length)
  })

  for (const v of data.vectors) {
    for (const mode of MODES) {
      it(`${v.hex} (${v.name}) passes text 4.5:1 and control edge 3:1 in ${mode}`, () => {
        const t = written(v.hex, mode)
        const s = SURFACES[mode]
        const pages = [s.canvas, s.surface, s.subtle]
        const { text, control_edge: edge } = data.thresholds
        // text
        for (const bg of pages) expect(contrast(t['accent-text'], bg), `accent-text on ${bg}`).toBeGreaterThanOrEqual(text)
        expect(contrast(t['accent-ink'], t['accent']), 'accent-ink on accent').toBeGreaterThanOrEqual(text)
        expect(contrast(t['accent-strong'], t['accent-soft']), 'accent-strong on accent-soft').toBeGreaterThanOrEqual(text)
        expect(contrast(t['accent-strong'], s.surface), 'accent-strong on surface').toBeGreaterThanOrEqual(text)
        // control edge
        expect(contrast(t['accent'], s.canvas), 'accent on canvas').toBeGreaterThanOrEqual(edge)
        for (const bg of pages) expect(contrast(t['focus'], bg), `focus on ${bg}`).toBeGreaterThanOrEqual(edge)
        // the expected values in the shared file (what notify/brand.py must produce too)
        const exp = (v.expected as Record<Mode, Record<string, string | boolean>>)[mode]
        expect(exp.pass).toBe(true)
        for (const k of KEYS) expect(t[k], `${k}; regenerate with src/design/__tests__/gen-brand-vectors.mjs only after a deliberate change`).toBe(exp[k.replace('-', '_')])
      })
    }
  }
})

describe('brandVars and brandCss', () => {
  it('writes the accent group, focus and a five-step ramp as oklch() for both modes', () => {
    for (const mode of MODES) {
      const vars = brandVars('#0F8C80', mode)
      expect(Object.keys(vars).sort()).toEqual(
        ['accent', 'accent-ink', 'accent-text', 'accent-soft', 'accent-strong', 'focus', 'ramp-1', 'ramp-2', 'ramp-3', 'ramp-4', 'ramp-5'].map((k) => `--color-${k}`).sort(),
      )
      for (const value of Object.values(vars)) expect(value).toMatch(/^oklch\(\d{1,3}\.\d{5}% \d\.\d{5} \d{1,3}\.\d{3}\)$/)
    }
  })

  it('keeps the tenant hue on the ramp and steps lightness up in order', () => {
    for (const mode of MODES) {
      const ramp = [1, 2, 3, 4, 5].map((i) => parseOklch(brandVars('#4361EE', mode)[`--color-ramp-${i}` as '--color-ramp-1'])!)
      const ls = ramp.map((r) => r.l)
      expect(mode === 'light' ? [...ls].sort((a, b) => b - a) : [...ls].sort((a, b) => a - b)).toEqual(ls)
      const base = parseOklch(brandVars('#4361EE', mode)['--color-accent'])!
      for (const r of ramp) expect(Math.abs(r.h - base.h)).toBeLessThan(6)
    }
  })

  it('dual-writes the old --bc-* triplets and the new --color-* tokens in :root and .dark (D-09)', () => {
    const css = brandCss({ primary_color: '#0F8C80' })
    const [root, dark] = css.split('\n')
    for (const block of [root, dark]) {
      expect(block).toMatch(/--bc-brand: \d+ \d+ \d+;/)
      expect(block).toMatch(/--bc-ring: \d+ \d+ \d+;/)
      expect(block).toMatch(/--color-accent: oklch\(/)
      expect(block).toMatch(/--color-ramp-5: oklch\(/)
    }
    expect(root.startsWith(':root {')).toBe(true)
    expect(dark.startsWith('.dark {')).toBe(true)
    // the old triplet and the new token describe the same colour
    const fill = brandTokens('#0F8C80', 'light')['--color-accent']
    expect(root).toContain(`--bc-brand: ${parseInt(fill.slice(1, 3), 16)} ${parseInt(fill.slice(3, 5), 16)} ${parseInt(fill.slice(5, 7), 16)};`)
  })
})
