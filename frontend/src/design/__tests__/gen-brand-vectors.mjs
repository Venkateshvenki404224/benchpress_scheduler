// Rewrites the `expected` block of app/benchpress_scheduler/design/brand-vectors.json from the current brand.js
// maths, keeping the vector list (name, hex), thresholds and notes. Run it after a deliberate change to the tenant
// maths (T-12 moves it to the new paper tokens), then read the diff:
//   node src/design/__tests__/gen-brand-vectors.mjs          (from app/frontend)
// brand-vectors.vitest.ts fails until the file matches brand.js, so a silent change cannot slip through.
import { readFileSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { brandTokens } from '../brand.js'

const file = fileURLToPath(new URL('../../../../benchpress_scheduler/design/brand-vectors.json', import.meta.url))
const data = JSON.parse(readFileSync(file, 'utf8'))
const KEYS = ['accent', 'accent-ink', 'accent-text', 'accent-soft', 'accent-strong', 'focus']
for (const v of data.vectors) {
  v.expected = {}
  for (const mode of ['light', 'dark']) {
    const t = brandTokens(v.hex, mode)
    v.expected[mode] = { pass: true, ...Object.fromEntries(KEYS.map((k) => [k.replace('-', '_'), t[`--color-${k}`]])) }
  }
}
writeFileSync(file, JSON.stringify(data, null, 2) + '\n')
console.log(`wrote ${file} (${data.vectors.length} vectors)`)
