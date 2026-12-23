// Issue #27, PR 3: a date, time, number or list that people read is written in the page's language, so its formatter
// gets pageLocale() (from '@/i18n'). This reads the app's sources with the TypeScript and Vue parsers and fails for a
// formatter with no locale, a fixed one, or only the browser's. ALLOWED lists the calls that compute and show
// nothing, and two deliberate exceptions that are shown: the short time zone names of lib/zones.ts and
// stores/booking.ts ('GMT+5:30', 'EST') stay English on every page.
//
// What it cannot see: a locale that arrives as a function parameter or an import (page-locale-output.vitest.ts
// renders those), and Intl reached through another name.
import { describe, expect, it } from 'vitest'
import ts from 'typescript'
import { codeBlocks, parseBlock, SOURCES, unwrap } from './__tests__/guard-sources'

interface Allowed {
  file: string
  /** The call starts like this (white space collapsed, quotes as '). */
  call: string
  times: number
  why: string
}

const ALLOWED: Allowed[] = [
  { file: 'lib/when.ts', call: 'Intl.DateTimeFormat()', times: 1, why: 'reads the browser\'s time zone' },
  { file: 'lib/when.ts', call: 'new Intl.DateTimeFormat(\'en\', { timeZone: tz })', times: 1, why: 'asks whether the zone exists' },
  { file: 'lib/when.ts', call: 'new Intl.DateTimeFormat(\'en-CA\'', times: 1, why: 'YYYY-MM-DD for grouping by day' },
  { file: 'lib/zones.ts', call: 'new Intl.DateTimeFormat(\'en\', { timeZone: zone })', times: 1, why: 'asks whether the zone exists' },
  { file: 'lib/zones.ts', call: 'Intl.DateTimeFormat()', times: 1, why: 'reads the browser\'s time zone' },
  { file: 'lib/zones.ts', call: 'new Intl.DateTimeFormat(\'en\', { timeZone: zone, timeZoneName: \'short\' })', times: 1, why: 'SHOWN, a deliberate exception: the zone list\'s short names (\'GMT+1\', \'EST\') stay English' },
  { file: 'stores/booking.ts', call: 'Intl.DateTimeFormat()', times: 1, why: 'reads the browser\'s time zone' },
  { file: 'stores/booking.ts', call: 'Intl.DateTimeFormat(undefined, { hour: \'numeric\' })', times: 1, why: 'asks whether the visitor\'s clock has 12 or 24 hours' },
  { file: 'stores/booking.ts', call: 'new Intl.DateTimeFormat(\'en\', { timeZone: tz, timeZoneName: \'short\' })', times: 1, why: 'SHOWN, a deliberate exception: the guest zone line\'s short name (\'GMT+5:30\') stays English' },
  { file: 'guest/lib/time.ts', call: 'new Intl.DateTimeFormat(\'en-CA\'', times: 1, why: 'YYYY-MM-DD for grouping by day' },
  { file: 'guest/lib/time.ts', call: 'new Intl.DateTimeFormat(\'en\', { timeZone: tz })', times: 1, why: 'asks whether the zone exists' },
  { file: 'guest/lib/time.ts', call: 'new Intl.DateTimeFormat(locale || \'en\'', times: 1, why: 'formatTime: English unless the caller gives a locale, and every caller must (checked below)' },
  { file: 'guest/lib/prefill.ts', call: 'new Intl.DateTimeFormat(\'en\', { timeZone: tz })', times: 1, why: 'asks whether the zone exists' },
]

const INTL = ['DateTimeFormat', 'NumberFormat', 'ListFormat', 'RelativeTimeFormat']
const METHODS = ['toLocaleString', 'toLocaleDateString', 'toLocaleTimeString']

interface Call {
  file: string
  line: number
  text: string
}

/** Where the locale stands in this call: its arguments and the index, or null when it formats nothing. */
function localeSlot(n: ts.Node): [ts.NodeArray<ts.Expression> | undefined, number] | null {
  if (!ts.isCallExpression(n) && !ts.isNewExpression(n)) return null
  const fn = n.expression
  if (ts.isPropertyAccessExpression(fn)) {
    if (ts.isIdentifier(fn.expression) && fn.expression.text === 'Intl' && INTL.includes(fn.name.text)) return [n.arguments, 0]
    return METHODS.includes(fn.name.text) ? [n.arguments, 0] : null
  }
  if (!ts.isIdentifier(fn)) return null
  if (fn.text === 'DateFormatter') return [n.arguments, 0]
  return fn.text === 'formatTime' ? [n.arguments, 3] : null
}

const mentions = (n: ts.Node, test: (n: ts.Node) => boolean): boolean => test(n) || !!ts.forEachChild(n, (c) => mentions(c, test) || undefined)

/** Can this locale be something that ignores the page: nothing, a fixed tag, or the browser's alone? */
function ignoresPage(node: ts.Expression, consts: Map<string, ts.Expression>, seen = new Set<string>()): boolean {
  const n = unwrap(node)
  if (mentions(n, (x) => ts.isCallExpression(x) && ts.isIdentifier(x.expression) && x.expression.text === 'pageLocale')) return false
  const again = (e: ts.Expression) => ignoresPage(e, consts, seen)
  if (ts.isStringLiteralLike(n) || ts.isArrayLiteralExpression(n) || ts.isVoidExpression(n) || n.kind === ts.SyntaxKind.NullKeyword) return true
  if (ts.isIdentifier(n)) {
    if (n.text === 'undefined') return true
    const value = consts.get(n.text)
    if (!value || seen.has(n.text)) return false // a parameter or an import: not visible here
    seen.add(n.text)
    return again(value)
  }
  if (ts.isPropertyAccessExpression(n)) {
    if (/^navigator\??\.languages?$/.test(n.getText())) return true
    // const loc = computed(() => ...), read as loc.value
    const ref = n.name.text === 'value' && ts.isIdentifier(n.expression) ? consts.get(n.expression.text) : undefined
    if (ref && ts.isCallExpression(ref) && ref.arguments[0] && ts.isArrowFunction(ref.arguments[0]) && !ts.isBlock(ref.arguments[0].body)) {
      return again(ref.arguments[0].body)
    }
    return false
  }
  if (ts.isConditionalExpression(n)) return again(n.whenTrue) || again(n.whenFalse)
  if (ts.isBinaryExpression(n)) {
    const op = n.operatorToken.kind
    if (op === ts.SyntaxKind.BarBarToken || op === ts.SyntaxKind.QuestionQuestionToken) return again(n.left) || again(n.right)
  }
  return false
}

function read(file: string, source: string): Call[] {
  const found: Call[] = []
  const consts = new Map<string, ts.Expression>() // the script blocks come first, so a template sees them
  for (const block of codeBlocks(file, source)) {
    const sf = parseBlock(block)
    const collect = (n: ts.Node) => {
      if (ts.isVariableDeclaration(n) && ts.isIdentifier(n.name) && n.initializer) consts.set(n.name.text, n.initializer)
      ts.forEachChild(n, collect)
    }
    const visit = (n: ts.Node) => {
      const slot = localeSlot(n)
      if (slot) {
        const locale = slot[0]?.[slot[1]]
        if (!locale || ignoresPage(locale, consts)) {
          found.push({
            file,
            line: block.line + sf.getLineAndCharacterOfPosition(n.getStart(sf)).line,
            text: n.getText(sf).replace(/\s+/g, ' ').replace(/"/g, '\''),
          })
        }
      }
      ts.forEachChild(n, visit)
    }
    collect(sf)
    visit(sf)
  }
  return found
}

const FOUND = Object.entries(SOURCES).flatMap(([file, source]) => read(file, source))
const matches = (a: Allowed, c: Call) => c.file === a.file && c.text.startsWith(a.call)

describe('the guard reads what it should', () => {
  const lines = (file: string, source: string) => read(file, source).map((c) => c.line)

  it('reports no locale, undefined, a fixed tag and the browser\'s alone', () => {
    const bad = [
      'new Intl.DateTimeFormat(undefined, {})',
      'new Intl.NumberFormat()',
      'n.toLocaleString()',
      'd.toLocaleDateString(\'en-GB\')',
      'new Intl.ListFormat(document.documentElement.lang || undefined)',
      'const locale = typeof navigator !== \'undefined\' ? navigator.language : undefined; new Intl.DateTimeFormat(locale)',
      'const loc = computed(() => props.locale || navigator.language || \'en-GB\'); new DateFormatter(loc.value, {})',
      'new Intl.RelativeTimeFormat([], {})',
      'formatTime(iso, tz, true)',
    ]
    expect(lines('x.ts', bad.map((l) => `{ ${l} }`).join('\n'))).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9])
  })

  it('accepts pageLocale(), however it gets there, and a locale handed in', () => {
    const good = `new Intl.DateTimeFormat(pageLocale(), {})
const nf = new Intl.NumberFormat(pageLocale())
new Intl.ListFormat(pageLocale() || document.documentElement.lang || 'en')
const loc = computed(() => props.locale || pageLocale() || navigator.language || 'en-GB'); new DateFormatter(loc.value, {})
function f(locale?: string) { return new Intl.ListFormat(locale) }
function g(locale = pageLocale()) { return n.toLocaleString(locale) }
formatTime(iso, tz, true, pageLocale())`
    expect(lines('x.ts', good)).toEqual([])
  })

  it('reads a handler of two statements and a dynamic argument', () => {
    const vue = '<template>\n  <p @click="a(); n.toLocaleString()" />\n  <p :[d.toLocaleDateString()]="x" />\n</template>'
    expect(lines('x.vue', vue)).toEqual([2, 3])
  })

  it('reads a template and names its line', () => {
    const vue = '<script setup lang="ts">\nconst a = 1\n</script>\n<template>\n  <p :title="d.toLocaleString()">\n    {{ n.toLocaleString() }}\n  </p>\n</template>'
    expect(lines('x.vue', vue)).toEqual([5, 6])
  })
})

describe('what people read is formatted for the page', () => {
  it('no formatter ignores the page language', () => {
    const lost = FOUND.filter((c) => !ALLOWED.some((a) => matches(a, c))).map((c) => `${c.file}:${c.line}  ${c.text.slice(0, 110)}`)
    expect(
      lost,
      `${lost.length} call(s) ignore the page language. Give them pageLocale() from '@/i18n'. A call that computes ` +
        'or parses and shows nothing goes into ALLOWED with the reason. ALLOWED also holds the time zone short names, ' +
        `which are shown and stay English on purpose; add no other shown text without that decision.\n${lost.join('\n')}\n`,
    ).toEqual([])
  })

  it('every entry of the allow list is still used, as often as it says', () => {
    const used = ALLOWED.map((a) => `${a.file}  ${a.call}  x${FOUND.filter((c) => matches(a, c)).length}`)
    expect(used).toEqual(ALLOWED.map((a) => `${a.file}  ${a.call}  x${a.times}`))
    for (const a of ALLOWED) expect(a.why.length).toBeGreaterThan(10)
  })
})
