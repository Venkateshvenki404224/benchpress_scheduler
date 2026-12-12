// T56-16 (gate 28): the compact lucide icon classes. Same icon shapes as frappe-ui's plugin (stroke 1.5), written once
// per class, with a shared rule for the mask, and a fraction of the bytes.
import postcss from 'postcss'
import tailwind from 'tailwindcss'
import { describe, expect, it } from 'vitest'
import icons, { ICONS_DIR, compactSvg, svgDataUri } from '../tailwind.icons.js'

// No Node types in this project's tsconfig: take fs the way tokens.vitest.ts does.
type Fs = { readFileSync(p: string, enc: 'utf8'): string }
const fs = (globalThis as unknown as { process: { getBuiltinModule(id: 'node:fs'): Fs } }).process.getBuiltinModule('node:fs')
const icon = (name: string) => fs.readFileSync(`${ICONS_DIR}/${name}.svg`, 'utf8')

async function css(html: string): Promise<string> {
  const out = await postcss([
    tailwind({ content: [{ raw: html, extension: 'html' }], corePlugins: { preflight: false }, plugins: [icons] }),
  ]).process('@tailwind base; @tailwind components;', { from: undefined })
  return out.css
}

describe('tailwind.icons.js', () => {
  it('keeps the shape: same elements and path data, stroke 1.5, root without class, width and height', () => {
    const raw = icon('app-window')
    const svg = compactSvg(raw)
    expect(svg.startsWith("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'")).toBe(true)
    expect(svg).not.toMatch(/<!--|class=|lucide-static/)
    expect(svg).toContain("stroke-width='1.5'")
    expect(svg).toContain("<rect x='2' y='4' width='20' height='16' rx='2'/>") // a child's width and height stay
    for (const d of raw.matchAll(/ d="([^"]+)"/g)) expect(svg).toContain(`d='${d[1]}'`)
    const uri = svgDataUri(raw)
    expect(uri.startsWith('data:image/svg+xml,%3Csvg ')).toBe(true)
    expect(uri).not.toMatch(/[<>#"]/)
  })

  it('emits only the icons used, the SVG once per class, and one shared mask rule', async () => {
    const out = await css('<span class="lucide-check size-4"></span><span class="x lucide-calendar"></span>')
    expect(out).toContain('.lucide-check:where(:not(svg))')
    expect(out).toContain('.lucide-calendar:where(:not(svg))')
    expect(out).not.toContain('.lucide-x:where')
    expect(out.match(/data:image\/svg\+xml/g)).toHaveLength(2)
    expect(out).toMatch(/:is\(\[class\^="lucide-"\], \[class\*=" lucide-"\]\):where\(:not\(svg\)\)/)
    expect(out).toContain('mask-image: var(--bp-icon, linear-gradient(transparent, transparent))')
    // An unknown name emits nothing of its own: the shared rule masks it to nothing.
    expect(await css('<span class="lucide-not-an-icon"></span>')).not.toContain('.lucide-not-an-icon')
  })

  it('is far smaller than one data URI written twice per class', async () => {
    const names = ['check', 'calendar', 'clock', 'x', 'chevron-down', 'globe', 'video', 'map-pin', 'user', 'mail']
    const out = await css(names.map((n) => `<span class="lucide-${n}"></span>`).join(''))
    const before = names.reduce((sum, n) => {
      const svg = icon(n).replace(/stroke-width="[^"]+"/g, 'stroke-width="1.5"').replace(/\s+/g, ' ').trim()
      return sum + 2 * encodeURIComponent(svg).length
    }, 0)
    // Only the icon rules (Tailwind's own base variables are in `out` too, and were there before).
    const iconRules = (out.match(/[^{}]*lucide[^{}]*\{[^}]*\}/g) || []).join('')
    expect(iconRules.length).toBeGreaterThan(0)
    expect(iconRules.length).toBeLessThan(before / 2)
  })
})
