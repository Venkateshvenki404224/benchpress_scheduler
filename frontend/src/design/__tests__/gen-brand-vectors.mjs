// Rewrites the `expected` block of app/benchpress_scheduler/design/brand-vectors.json from the current brand.js
// maths, keeping the vector list (name, hex), thresholds and notes. Run it after a deliberate change to the tenant
// maths, then read the diff:
//   node src/design/__tests__/gen-brand-vectors.mjs          (from app/frontend)
// brand-vectors.vitest.ts fails until the file matches brand.js, so a silent change cannot slip through.
import { readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { brandTokens, contrast, SURFACES } from '../brand.js'

const file = fileURLToPath(new URL('../../../../benchpress_scheduler/design/brand-vectors.json', import.meta.url))
const data = JSON.parse(readFileSync(file, 'utf8'))
data.surfaces = 'Checked against brand-defaults.json surfaces (paper, paper-2 and sunk per mode, equal to tokens.css). `lowest` is the lowest ratio of each pair, 2 decimals.'
data.checks = {
  text: ['accent_text on paper, paper-2 and sunk', 'accent_ink on accent', 'accent_strong on accent_soft, paper, paper-2 and sunk', 'focus on paper, paper-2 and sunk'],
  control_edge: ['accent on paper, paper-2 and sunk'],
}
const KEYS = ['accent', 'accent-ink', 'accent-text', 'accent-soft', 'accent-strong', 'focus']
for (const v of data.vectors) {
  v.expected = {}
  for (const mode of ['light', 'dark']) {
    const t = brandTokens(v.hex, mode)
    const s = SURFACES[mode]
    const grounds = [s.paper, s['paper-2'], s.sunk]
    const low = (fg, bgs) => Number(Math.min(...bgs.map((b) => contrast(fg, b))).toFixed(2))
    v.expected[mode] = {
      pass: true,
      ...Object.fromEntries(KEYS.map((k) => [k.replace('-', '_'), t[`--color-${k}`]])),
      lowest: {
        accent: low(t['--color-accent'], grounds),
        accent_ink: low(t['--color-accent-ink'], [t['--color-accent']]),
        accent_text: low(t['--color-accent-text'], grounds),
        accent_strong: low(t['--color-accent-strong'], [...grounds, t['--color-accent-soft']]),
      },
    }
  }
}
writeFileSync(file, JSON.stringify(data, null, 2) + '\n')
console.log(`wrote ${file} (${data.vectors.length} vectors)`)
