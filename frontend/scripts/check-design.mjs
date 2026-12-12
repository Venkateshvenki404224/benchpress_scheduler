#!/usr/bin/env node
// check-design.mjs: proves "tokens only" (plan 40 §8.4 rule 4, §8.5; T-14; 31 §2.6 F2, F3, F9; REQ M4, D5, D6).
// Run with `yarn check:design`; exits 1 when it finds a problem.
//
// Source rules, in every .vue, .ts, .js, .mjs and .css file under src/ (test files excepted: *.vitest.ts, *.test.ts,
// *.spec.ts, __tests__/, test-setup.ts; JSON is never read, so app/benchpress_scheduler/design/*.json is excepted):
//   colour-literal   a hex colour (#RGB, #RGBA, #RRGGBB, #RRGGBBAA) or rgb(, rgba(, hsl(, hsla(, oklch(, oklab( outside
//                    src/design/tokens.css (and the one recorded file exception below)
//   font-family      a font-family declaration whose value is not only var(--font-*), or a Tailwind font-[...] class,
//                    outside src/design/tokens.css
//   palette-class    a Tailwind palette colour class (bg-teal-700, text-gray-500, border-white, ...)
//   uppercase        the uppercase utility or text-transform: uppercase
//   tracking         a tracking-* utility
//   apply            @apply
//   alpha-modifier   an alpha modifier on a colour utility (bg-accent/10, border-edge/[.5]); text-<size>/<n> is a
//                    line height, not a colour, and is not reported
// Built rule, in every .js and .css file of the built frontend (../benchpress_scheduler/public/frontend):
//   built-brand      the words Hallmark, Vristo or Nunito (any case) or Care (as a word, capitalised) (plan §8.5)
//
// Comments are removed before matching (line numbers kept), so a note that names a colour is not a style. Strings
// are kept: a class list in a .ts helper is read like a template (sloplint does not read .ts or .js, 31 F2).
//
// Usage: node scripts/check-design.mjs [--root <frontend dir>] [--built <dir>] [--json] [--self-test]
import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs'
import { join, relative, dirname, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'
import { spawnSync } from 'node:child_process'

const HERE = dirname(fileURLToPath(import.meta.url))
const args = process.argv.slice(2)
const flag = (name) => args.includes(name)
const opt = (name) => {
  const i = args.indexOf(name)
  return i >= 0 ? args[i + 1] : undefined
}
if (flag('--self-test')) process.exit(selfTest())

const ROOT = resolve(opt('--root') ?? join(HERE, '..'))
const SRC = join(ROOT, 'src')
const BUILT = resolve(opt('--built') ?? join(ROOT, '..', 'benchpress_scheduler', 'public', 'frontend'))
const rel = (p) => relative(ROOT, p).split(sep).join('/')

// The token file may hold every literal; it is the one place colours and font names are written.
const TOKEN_FILE = 'src/design/tokens.css'
// Recorded exceptions, rule by rule. Keep this list short; each entry says why.
const FILE_EXCEPTIONS = {
  'src/design/brand.js': {
    rules: ['colour-literal'],
    reason: "the tenant layer (31 D4) turns the tenant's saved hex colour into oklch() token values at run time; " +
      'its contrast maths needs the black and white end points',
  },
}

const require = createRequire(join(HERE, '..', 'package.json'))
const { parse } = require('@vue/compiler-sfc')

const PALETTE = 'slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose'
const COLOUR_PREFIX = 'bg|text|border(?:-[xytblrse])?|ring|ring-offset|fill|stroke|divide|outline|decoration|placeholder|from|via|to|shadow|caret|accent'
const TEXT_SIZES = new Set(['xs', 'sm', 'base', 'md', 'lg', 'xl', '2xl', '3xl', '4xl', '5xl', '6xl', '7xl', '8xl', '9xl'])
const RULES = [
  { id: 'colour-literal', re: /(?<![\w&#/-])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w-])/g,
    msg: (m) => `colour literal ${m[0]}; use a token (bg-paper, text-ink-2, var(--color-...))` },
  { id: 'colour-literal', re: /(?<![\w-])(?:rgba?|hsla?|oklch|oklab)\(/g,
    msg: (m) => `colour function ${m[0]}; colours live in ${TOKEN_FILE} only` },
  { id: 'font-family', re: /font-family\s*:\s*([^;}"\n]*)/g,
    skip: (m) => /^\s*(?:var\(--font-[\w-]+\)\s*|inherit\s*)$/.test(m[1]),
    msg: (m) => `font-family: ${m[1].trim()}; use font-sans or var(--font-...)` },
  { id: 'font-family', re: /(?<![\w-])font-\[[^\]]+\]/g, msg: (m) => `arbitrary font class ${m[0]}; use font-sans` },
  { id: 'palette-class', re: new RegExp(`(?<![\\w-])(?:${COLOUR_PREFIX})-(?:(?:${PALETTE})-(?:50|[1-9]00|950)|white|black)(?![\\w-])`, 'g'),
    msg: (m) => `Tailwind palette class ${m[0]}; use a token colour (paper, ink, accent, ok, warn, danger, ...)` },
  { id: 'uppercase', re: /(?<![\w-])uppercase(?![\w-])/g, msg: () => 'uppercase (tracked capitals are not used); write the words in sentence case' },
  { id: 'tracking', re: /(?<![\w-])tracking-(?:\[[^\]]*\]|[\w.-]+)/g, msg: (m) => `${m[0]}: letter spacing utility; the type tokens set the spacing` },
  { id: 'apply', re: /@apply\b/g, msg: () => '@apply; write the utilities in the template (31 D6)' },
  { id: 'alpha-modifier', re: new RegExp(`(?<![\\w/-])(?:${COLOUR_PREFIX})-([a-z][\\w-]*?)\\/(?:\\d{1,3}|\\[[^\\]\\s]+\\])(?![\\w/])`, 'g'),
    skip: (m) => m[0].startsWith('text-') && TEXT_SIZES.has(m[1]),
    msg: (m) => `alpha modifier ${m[0]} on a colour; the theme has no alpha colours (use a -soft token)` },
]

// ---- comment removal (keeps offsets and newlines) ----
const blank = (s) => s.replace(/[^\n]/g, ' ')
function stripCss(t) {
  let out = ''
  for (let i = 0; i < t.length;) {
    const c = t[i]
    if (c === '/' && t[i + 1] === '*') {
      const end = t.indexOf('*/', i + 2)
      const stop = end < 0 ? t.length : end + 2
      out += blank(t.slice(i, stop)); i = stop
    } else if (c === '"' || c === "'") {
      let j = i + 1
      while (j < t.length && t[j] !== c && t[j] !== '\n') j += t[j] === '\\' ? 2 : 1
      out += t.slice(i, j + 1); i = j + 1
    } else { out += c; i++ }
  }
  return out
}
function stripJs(t) {
  let out = ''
  let prev = '' // last significant character, to tell a regex literal from a division
  for (let i = 0; i < t.length;) {
    const c = t[i]
    const n = t[i + 1]
    if (c === '/' && n === '/') {
      const end = t.indexOf('\n', i)
      const stop = end < 0 ? t.length : end
      out += blank(t.slice(i, stop)); i = stop
    } else if (c === '/' && n === '*') {
      const end = t.indexOf('*/', i + 2)
      const stop = end < 0 ? t.length : end + 2
      out += blank(t.slice(i, stop)); i = stop
    } else if (c === '"' || c === "'" || c === '`') {
      let j = i + 1
      while (j < t.length && t[j] !== c) j += t[j] === '\\' ? 2 : 1
      out += t.slice(i, j + 1); i = j + 1; prev = c
    } else if (c === '/' && (prev === '' || /[(,=:[!&|?{};+\-*%<>~^]/.test(prev) || /\b(?:return|typeof|case|in|of)\s*$/.test(out.slice(-16)))) {
      let j = i + 1
      let cls = false
      while (j < t.length && t[j] !== '\n') {
        if (t[j] === '\\') { j += 2; continue }
        if (t[j] === '[') cls = true
        else if (t[j] === ']') cls = false
        else if (t[j] === '/' && !cls) break
        j++
      }
      out += t.slice(i, j + 1); i = j + 1; prev = '/'
    } else {
      out += c
      if (!/\s/.test(c)) prev = c
      i++
    }
  }
  return out
}
function stripVue(t, file) {
  const { descriptor } = parse(t, { filename: file })
  const blocks = [descriptor.script, descriptor.scriptSetup, ...descriptor.styles].filter(Boolean)
  let out = t.replace(/<!--[\s\S]*?-->/g, blank) // template comments (blocks are replaced again below)
  for (const b of blocks) {
    const { start, end } = b.loc
    const body = t.slice(start.offset, end.offset)
    const clean = b.type === 'style' ? stripCss(body) : stripJs(body)
    out = out.slice(0, start.offset) + clean + out.slice(end.offset)
  }
  return out
}

// ---- walk ----
function walk(dir, out = []) {
  if (!existsSync(dir)) return out
  for (const name of readdirSync(dir)) {
    if (name === 'node_modules' || name.startsWith('.')) continue
    const p = join(dir, name)
    if (statSync(p).isDirectory()) walk(p, out)
    else out.push(p)
  }
  return out
}
const isTest = (p) => /\.(vitest|test|spec)\.[cm]?[jt]sx?$/.test(p) || p.includes(`${sep}__tests__${sep}`) ||
  p.endsWith(`${sep}test-setup.ts`)
const lineStarts = (t) => { const s = [0]; for (let i = 0; i < t.length; i++) if (t[i] === '\n') s.push(i + 1); return s }
const position = (starts, index) => {
  let lo = 0, hi = starts.length - 1
  while (lo < hi) { const mid = (lo + hi + 1) >> 1; if (starts[mid] <= index) lo = mid; else hi = mid - 1 }
  return { line: lo + 1, col: index - starts[lo] + 1 }
}

const problems = []
const files = walk(SRC).filter((p) => /\.(vue|[cm]?[jt]s|css)$/.test(p) && !/\.d\.ts$/.test(p) && !isTest(p))
for (const file of files) {
  const r = rel(file)
  const raw = readFileSync(file, 'utf8')
  const text = file.endsWith('.vue') ? stripVue(raw, file) : file.endsWith('.css') ? stripCss(raw) : stripJs(raw)
  const starts = lineStarts(text)
  const lines = raw.split('\n')
  for (const rule of RULES) {
    if (r === TOKEN_FILE && (rule.id === 'colour-literal' || rule.id === 'font-family')) continue
    if (FILE_EXCEPTIONS[r]?.rules.includes(rule.id)) continue
    for (const m of text.matchAll(rule.re)) {
      if (rule.skip?.(m)) continue
      const { line, col } = position(starts, m.index)
      problems.push({ file: r, line, col, rule: rule.id, message: rule.msg(m), source: lines[line - 1].trim().slice(0, 120) })
    }
  }
}

// ---- built assets ----
const BRAND = [/\b(?:Hallmark|Vristo|Nunito)\b/gi, /\bCare\b/g]
let builtFiles = []
if (existsSync(BUILT)) {
  builtFiles = walk(BUILT).filter((p) => /\.(js|css)$/.test(p))
  for (const file of builtFiles) {
    const text = readFileSync(file, 'utf8')
    for (const re of BRAND) {
      for (const m of text.matchAll(re)) {
        const ctx = text.slice(Math.max(0, m.index - 40), m.index + m[0].length + 40).replace(/\s+/g, ' ')
        problems.push({ file: relative(ROOT, file).split(sep).join('/'), line: lineStarts(text).filter((s) => s <= m.index).length,
          col: 1, rule: 'built-brand', message: `"${m[0]}" in a built file; it must not ship (plan §8.5)`, source: ctx })
      }
    }
  }
}

// ---- report ----
problems.sort((a, b) => a.file.localeCompare(b.file) || a.line - b.line || a.col - b.col)
const byRule = {}
for (const p of problems) byRule[p.rule] = (byRule[p.rule] ?? 0) + 1
const byFile = {}
for (const p of problems) byFile[p.file] = (byFile[p.file] ?? 0) + 1
const result = { root: ROOT, built: existsSync(BUILT) ? BUILT : null, files: files.length, built_files: builtFiles.length,
  problems: problems.length, by_rule: byRule, by_file: byFile, exceptions: FILE_EXCEPTIONS, items: problems }
if (flag('--json')) {
  console.log(JSON.stringify(result, null, 2))
} else {
  for (const p of problems) console.log(`${p.file}:${p.line}:${p.col}  ${p.rule}  ${p.message}\n    ${p.source}`)
  console.log('')
  if (!existsSync(BUILT)) console.log(`note: no built frontend at ${BUILT}; built-brand not checked (run yarn build)`)
  console.log(`check:design: ${files.length} source files, ${builtFiles.length} built files, ${problems.length} problem(s)`)
  for (const [rule, n] of Object.entries(byRule).sort()) console.log(`  ${rule.padEnd(16)} ${n}`)
  const top = Object.entries(byFile).sort((a, b) => b[1] - a[1]).slice(0, 10)
  if (top.length) console.log(`most: ${top.map(([f, n]) => `${f} ${n}`).join(', ')}`)
}
process.exit(problems.length ? 1 : 0)

// ---- self-test ----
function selfTest() {
  const base = join(HERE, '__fixtures__', 'check-design')
  const run = (dir) => spawnSync(process.execPath, [fileURLToPath(import.meta.url), '--root', join(base, dir), '--built',
    join(base, dir, 'built'), '--json'], { encoding: 'utf8' })
  let ok = true
  const pass = run('pass')
  const passOut = JSON.parse(pass.stdout)
  if (pass.status !== 0 || passOut.problems !== 0) {
    ok = false
    console.log(`FAIL pass fixture: exit ${pass.status}, ${passOut.problems} problem(s)`)
    for (const p of passOut.items) console.log(`  ${p.file}:${p.line} ${p.rule} ${p.message}`)
  } else console.log(`ok   pass fixture: exit 0, 0 problems (${passOut.files} source, ${passOut.built_files} built files)`)
  const fail = run('fail')
  const failOut = JSON.parse(fail.stdout)
  const expected = JSON.parse(readFileSync(join(base, 'fail', 'expected.json'), 'utf8'))
  const wrong = [...new Set([...Object.keys(expected.by_rule), ...Object.keys(failOut.by_rule)])]
    .filter((rule) => (failOut.by_rule[rule] ?? 0) !== (expected.by_rule[rule] ?? 0))
  if (fail.status !== 1 || wrong.length) {
    ok = false
    console.log(`FAIL fail fixture: exit ${fail.status}`)
    for (const rule of wrong) console.log(`  ${rule}: expected ${expected.by_rule[rule] ?? 0}, got ${failOut.by_rule[rule] ?? 0}`)
    for (const p of failOut.items) console.log(`    ${p.file}:${p.line} ${p.rule} ${p.message}`)
  } else {
    console.log(`ok   fail fixture: exit 1, ${failOut.problems} problems, every rule caught (${Object.keys(expected.by_rule).length} rules)`)
  }
  console.log(ok ? 'check-design self-test passed' : 'check-design self-test FAILED')
  return ok ? 0 : 1
}
