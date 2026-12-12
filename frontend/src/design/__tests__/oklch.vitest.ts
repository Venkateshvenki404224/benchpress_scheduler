// sRGB -> OKLCH -> sRGB round trip (plan 40 D-16, gate 12; 31 D4): the oklch() text brand.js writes, with 5/5/3
// decimals, must return the same 8-bit colour, so the shared vectors stay valid for brand.js and notify/brand.py.
import { describe, expect, it } from 'vitest'
import { hexToOklch, oklchCss, oklchToHex, parseOklch, rgbToHex, brandTokens } from '../brand.js'
import vectors from '../../../../benchpress_scheduler/design/brand-vectors.json'
import swatches from '../../../../benchpress_scheduler/design/swatches.json'

const roundTrip = (hex: string) => oklchToHex(parseOklch(oklchCss(hex))!)

describe('OKLCH conversion', () => {
  it('matches the CSS Color 4 reference values', () => {
    // https://www.w3.org/TR/css-color-4/#ok-lab : sRGB red is oklch(62.796% 0.25768 29.234)
    expect(oklchCss('#FF0000')).toBe('oklch(62.79554% 0.25768 29.234)')
    expect(oklchCss('#FFFFFF')).toBe('oklch(100.00000% 0.00000 0.000)')
    expect(oklchCss('#000000')).toBe('oklch(0.00000% 0.00000 0.000)')
    expect(hexToOklch('#808080')!.c).toBeLessThan(1e-6)
  })

  it('writes oklch(L% C H) with 5, 5 and 3 decimals', () => {
    expect(oklchCss('#0F8C80')).toMatch(/^oklch\(\d{1,3}\.\d{5}% \d\.\d{5} \d{1,3}\.\d{3}\)$/)
    expect(oklchCss('not a colour')).toBe('')
    expect(parseOklch('oklch(0.5 0.1 180)')).toEqual({ l: 0.5, c: 0.1, h: 180 })
    expect(parseOklch('#0F8C80')).toBeNull()
  })

  it('is lossless at 8 bits on every vector, every derived colour and every swatch', () => {
    const all = new Set<string>()
    for (const v of vectors.vectors) {
      all.add(v.hex.toUpperCase())
      for (const mode of ['light', 'dark'] as const) for (const hex of Object.values(brandTokens(v.hex, mode))) all.add(hex)
    }
    for (const s of [...swatches.branding, ...swatches.event_type]) all.add(s.value)
    for (const hex of all) expect(roundTrip(hex), hex).toBe(hex)
  })

  it('is lossless at 8 bits across the sRGB cube (every 5th step per channel)', () => {
    let bad: string[] = []
    for (let r = 0; r < 256; r += 5)
      for (let g = 0; g < 256; g += 5)
        for (let b = 0; b < 256; b += 5) {
          const hex = rgbToHex([r, g, b])
          if (roundTrip(hex) !== hex) bad.push(hex)
        }
    expect(bad).toEqual([])
  })
})
