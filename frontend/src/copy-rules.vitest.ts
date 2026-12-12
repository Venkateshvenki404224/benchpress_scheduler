// Copy rules (plan 40 §8.6, T-14; REQ STD-06): no "please", "invalid", "oops" or "sorry", and none of the buzzwords,
// in any string a user reads through __(). An error says what went wrong and what to do
// (https://design-system.service.gov.uk/components/error-message/).
//
// No exception list: the 12 strings that broke the rule at aed3158 were rewritten by fe2 in T-30 to T-32, and T-47
// deleted the baseline, so every hit fails.
import { describe, expect, it } from 'vitest'

// Every app source file as text (Vite's ?raw), tests and type declarations left out.
const SOURCES = import.meta.glob(
  ['./**/*.{vue,ts,js}', '!./**/*.vitest.ts', '!./**/*.test.ts', '!./**/*.spec.ts', '!./**/__tests__/**', '!./**/*.d.ts',
    '!./test-setup.ts'],
  { query: '?raw', import: 'default', eager: true },
) as Record<string, string>

export const FORBIDDEN = [
  'please', 'invalid', 'oops', 'sorry',
  // plan §8.6 buzzwords, with their usual forms
  'seamless', 'seamlessly', 'robust', 'empower', 'empowers', 'empowered', 'empowering', 'unlock', 'unlocks', 'unlocked',
  'unlocking', 'effortless', 'effortlessly', 'supercharge', 'supercharges', 'supercharged', 'leverage', 'leverages',
  'leveraged', 'leveraging', 'streamline', 'streamlines', 'streamlined', 'streamlining', 'elevate', 'elevates',
  'elevated', 'elevating', 'cutting-edge', 'game-changing',
]
const WORD = new RegExp(`(?<![\\w-])(${FORBIDDEN.map((w) => w.replace('-', '\\-')).join('|')})(?![\\w-])`, 'gi')
// __('...'), __("...") and __(`...`) with a literal first argument, in templates and scripts alike.
const CALL = /(?<![\w$.])__\(\s*(['"`])((?:\\.|(?!\1)[^\\])*)\1/g

type Hit = { file: string; text: string; words: string[] }

export function hitsIn(file: string, source: string): Hit[] {
  const out: Hit[] = []
  for (const m of source.matchAll(CALL)) {
    const words = [...m[2].matchAll(WORD)].map((w) => w[1].toLowerCase())
    if (words.length) out.push({ file, text: m[2], words })
  }
  return out
}

function scan() {
  let calls = 0
  const hits: Hit[] = []
  for (const [path, source] of Object.entries(SOURCES)) {
    calls += [...source.matchAll(CALL)].length
    hits.push(...hitsIn(path.replace(/^\.\//, ''), source))
  }
  return { calls, hits }
}

describe('copy rules (plan 40 §8.6)', () => {
  it('the matcher catches each forbidden word and leaves look-alikes alone', () => {
    for (const w of FORBIDDEN) {
      expect(hitsIn('x.ts', `__('A ${w} word.')`), w).toHaveLength(1)
      expect(hitsIn('x.ts', `__("${w[0].toUpperCase()}${w.slice(1)}, then go on.")`), w).toHaveLength(1)
    }
    for (const ok of ['Pleased to meet you.', 'Validity: one day.', 'A sorrowful tune.', 'Elevator pitch.', 'Unlockable']) {
      expect(hitsIn('x.ts', `__('${ok}')`), ok).toHaveLength(0)
    }
    // Only __() strings count: an error code or a comment is not copy.
    expect(hitsIn('x.ts', "const code = 'INVALID' // please ignore")).toHaveLength(0)
    expect(hitsIn('x.vue', `<p>{{ __('That code is invalid.') }}</p>`)).toHaveLength(1)
  })

  it('reads the __() strings of the app', () => {
    expect(Object.keys(SOURCES)).toContain('./stores/booking.ts')
    expect(Object.keys(SOURCES).some((p) => p.includes('__tests__') || p.endsWith('.vitest.ts'))).toBe(false)
    expect(scan().calls).toBeGreaterThan(200)
  })

  it('no __() string breaks the copy rules', () => {
    const report = scan().hits.map((h) => `${h.file}: "${h.text}" (${h.words.join(', ')})`)
    expect(report, 'Rewrite these strings: say what went wrong and what to do, without please, invalid, oops, sorry ' +
      'or buzzwords (plan 40 §8.6)').toEqual([])
  })
})
