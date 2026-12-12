#!/usr/bin/env node
// check-ui-kit.mjs: proves "every control is a Ui* component built on Reka UI" (plan 40 §8.4 rules 1-2, T-14;
// 31 §2.6; REQ RK-02, RK-03, RK-04, RK-11). Run with `yarn check:kit`; exits 1 when it finds a problem.
//
// Fails on:
//   reka-import       an import of reka-ui outside src/components/ui (test files excepted)
//   raw-element       a raw <button>, <input>, <textarea>, <select>, <dialog>, <a> or <RouterLink> in a template
//                     outside the kit (the recorded exceptions in components/ui/exceptions.json excepted)
//   widget-role       role="<widget role>" on a native tag in a template outside the kit (a role prop passed to a
//                     Ui* component is the component's business)
//   tabindex-0        tabindex="0" on a non-interactive native tag outside the kit
//   click-native      @click (v-on:click) on a non-interactive native tag outside the kit
//   contenteditable   contenteditable anywhere in a template (kit included)
//   v-html            v-html anywhere in a template (kit included; plan §8.1 rule 6)
//   kit-no-reka       a Ui*.vue that imports neither reka-ui nor another Ui* component
//   kit-no-header     a Ui*.vue whose header lacks the Reka docs link or the APG link ('APG: none (...)' counts)
//   kit-no-vitest     a Ui*.vue that no *.vitest.ts under components/ui names
//   kit-no-export     a Ui*.vue that components/ui/index.ts does not export
//   kit-no-readme     a Ui*.vue without its row in components/ui/README.md
//   exceptions-drift  README.md's "Recorded exceptions" table and exceptions.json differ
//   vue-sonner        vue-sonner imported in src or listed in package.json (frappe-ui 1.1.0 still depends on it, so
//                     yarn.lock keeps a transitive block; check-bundle.mjs proves no built chunk carries it)
//   reka-lock         yarn.lock without exactly one reka-ui block resolving to the pinned version, or package.json
//                     not pinning that exact version
//   legacy-variant    <UiButton variant="solid|success|outline|subtle|outline-primary|outline-danger|ghost|link">
//                     (counted per name; the gate target is 0)
//
// Templates are read as an AST through @vue/compiler-sfc (installed with Vue), not with regex, so a Ui* inside a
// slot or a v-if branch is seen exactly once. Output: "file:line:col  <tag>  rule  message", then a count per rule.
//
// Usage: node scripts/check-ui-kit.mjs [--root <frontend dir>] [--json] [--self-test]
//   --root       the frontend folder to check (default: the folder above this script)
//   --json       print one JSON object instead of text
//   --self-test  run the script on scripts/__fixtures__/check-ui-kit/{pass,fail} and check the outcome
import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs'
import { join, relative, dirname, resolve, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createRequire } from 'node:module'
import { spawnSync } from 'node:child_process'

const HERE = dirname(fileURLToPath(import.meta.url))
const REKA_VERSION = '2.12.0'
const RAW_TAGS = new Set(['button', 'input', 'textarea', 'select', 'dialog', 'a', 'routerlink', 'router-link'])
// Native tags that are interactive by themselves; @click or tabindex on them is not a hand-made widget (the raw
// ones are reported as raw-element already).
const INTERACTIVE_NATIVE = new Set(['button', 'a', 'input', 'select', 'textarea', 'summary', 'option', 'dialog'])
// WAI-ARIA 1.2 widget and composite roles, plus the window roles a page must not hand-make.
// https://www.w3.org/TR/wai-aria-1.2/#widget_roles
const WIDGET_ROLES = new Set([
  'button', 'checkbox', 'gridcell', 'link', 'menuitem', 'menuitemcheckbox', 'menuitemradio', 'option', 'radio',
  'scrollbar', 'searchbox', 'slider', 'spinbutton', 'switch', 'tab', 'textbox', 'treeitem', 'combobox', 'grid',
  'listbox', 'menu', 'menubar', 'radiogroup', 'tablist', 'tree', 'treegrid', 'dialog', 'alertdialog', 'tooltip',
])
const DEFAULT_LEGACY = ['solid', 'success', 'outline', 'subtle', 'outline-primary', 'outline-danger', 'ghost', 'link']

const args = process.argv.slice(2)
const flag = (name) => args.includes(name)
const opt = (name) => {
  const i = args.indexOf(name)
  return i >= 0 ? args[i + 1] : undefined
}

if (flag('--self-test')) process.exit(selfTest())

const ROOT = resolve(opt('--root') ?? join(HERE, '..'))
const SRC = join(ROOT, 'src')
const KIT = join(SRC, 'components', 'ui')
const rel = (p) => relative(ROOT, p).split(sep).join('/')

// @vue/compiler-sfc is resolved from the real frontend (fixtures have no node_modules).
const require = createRequire(join(HERE, '..', 'package.json'))
const { parse } = require('@vue/compiler-sfc')

const problems = []
const add = (file, line, col, tag, rule, message) => problems.push({ file, line, col, tag, rule, message })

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
const inKit = (p) => p.startsWith(KIT + sep)
const lineOf = (text, index) => text.slice(0, index).split('\n').length

// ---- exceptions.json (RK-09) ----
let exceptions = []
const exceptionsPath = join(KIT, 'exceptions.json')
if (existsSync(exceptionsPath)) {
  try {
    exceptions = JSON.parse(readFileSync(exceptionsPath, 'utf8')).exceptions ?? []
  } catch (e) {
    add(rel(exceptionsPath), 1, 1, '-', 'exceptions-drift', `exceptions.json does not parse: ${e.message}`)
  }
}
// "rect[tabindex]" -> {tag: 'rect', attr: 'tabindex'}; "[role=tooltip]" -> {attr: 'role', value: 'tooltip'};
// "input[type=file]" -> {tag: 'input', attr: 'type', value: 'file'}; "*" -> everything.
function parseSelector(s) {
  const m = /^([\w-]*|\*)(?:\[([\w-]+)(?:=([\w-]+))?\])?$/.exec(s.trim())
  if (!m) return null
  return { tag: m[1] === '*' || m[1] === '' ? null : m[1].toLowerCase(), attr: m[2] ?? null, value: m[3] ?? null }
}
// True when a recorded exception covers <tag> (with attribute attr=value) in this file. A selector without an
// attribute covers the tag whatever its attributes; "*" covers everything in the file.
function allowed(file, tag, attr, value) {
  const fileRel = rel(file)
  for (const ex of exceptions) {
    if (!(ex.files ?? []).includes(fileRel)) continue
    for (const sel of ex.elements ?? []) {
      const s = parseSelector(sel)
      if (!s) continue
      if (s.tag && s.tag !== tag) continue
      if (!s.attr) return true
      if (s.attr === attr && (s.value === null || s.value === value)) return true
    }
  }
  return false
}

// ---- templates ----
function attrOf(node, name) {
  for (const p of node.props) {
    if (p.type === 6 && p.name.toLowerCase() === name) return { kind: 'static', value: p.value?.content ?? '' }
    if (p.type === 7 && p.name === 'bind' && p.arg?.type === 4 && p.arg.content.toLowerCase() === name) {
      return { kind: 'bound', value: p.exp?.content ?? '' }
    }
  }
  return null
}
const literals = (expr) => [...expr.matchAll(/(['"`])((?:\\.|(?!\1)[^\\])*)\1/g)].map((m) => m[2])

function checkTemplate(file, ast, legacy, legacyCounts) {
  const kit = inKit(file)
  const visit = (node) => {
    for (const child of node.children ?? []) {
      if (child.type !== 1) continue
      const tag = child.tag
      const low = tag.toLowerCase()
      const native = child.tagType === 0
      const { line, column } = child.loc.start
      const here = (rule, message) => add(rel(file), line, column, `<${tag}>`, rule, message)

      // v-html and contenteditable: everywhere
      for (const p of child.props) {
        if (p.type === 7 && p.name === 'html') here('v-html', 'v-html renders unescaped HTML; render text instead')
        const isCE = (p.type === 6 && p.name.toLowerCase() === 'contenteditable') ||
          (p.type === 7 && p.name === 'bind' && p.arg?.content?.toLowerCase() === 'contenteditable')
        if (isCE) here('contenteditable', 'contenteditable makes a hand-made text field; use UiInput or UiTextarea')
      }

      if (!kit) {
        // raw controls
        if (RAW_TAGS.has(low) && (native || low === 'routerlink' || low === 'router-link')) {
          const type = attrOf(child, 'type')
          const typeValue = type?.kind === 'static' ? type.value : null
          if (!allowed(file, low, 'type', typeValue)) {
            const use = { a: 'UiLink or UiButton', routerlink: 'UiLink or UiButton :to', 'router-link': 'UiLink or UiButton :to',
              button: 'UiButton', input: 'UiInput (or another Ui* field)', textarea: 'UiTextarea', select: 'UiSelect',
              dialog: 'UiDialog, UiAlertDialog or UiDrawer' }[low]
            here('raw-element', `raw <${tag}> outside the kit; use ${use}`)
          }
        }
        // <component is="button"> is the same thing
        if (low === 'component') {
          const is = attrOf(child, 'is')
          const values = is ? (is.kind === 'static' ? [is.value] : literals(is.value)) : []
          for (const v of values) {
            if (RAW_TAGS.has(v.toLowerCase())) here('raw-element', `<component is="${v}"> renders a raw control; use a Ui* component`)
          }
        }
        // widget roles
        const role = native ? attrOf(child, 'role') : null
        if (role) {
          const values = role.kind === 'static' ? [role.value] : literals(role.value)
          for (const v of values) {
            const r = v.trim().toLowerCase()
            if (WIDGET_ROLES.has(r) && !allowed(file, low, 'role', r)) {
              here('widget-role', `role="${r}" makes a hand-made widget; use the Ui* component for it`)
            }
          }
        }
        // tabindex=0 and @click on a non-interactive native tag
        if (native && !INTERACTIVE_NATIVE.has(low)) {
          const ti = attrOf(child, 'tabindex')
          if (ti) {
            const zero = ti.kind === 'static' ? ti.value.trim() === '0' : /^\s*['"]?0['"]?\s*$/.test(ti.value)
            if (zero && !allowed(file, low, 'tabindex', null)) {
              here('tabindex-0', `tabindex="0" on <${tag}> makes a hand-made widget; use UiButton or a Ui* control`)
            }
          }
          const click = child.props.some((p) => p.type === 7 && p.name === 'on' && p.arg?.content?.toLowerCase() === 'click')
          if (click && !allowed(file, low, 'onclick', null)) {
            here('click-native', `@click on <${tag}> is not reachable by keyboard; use UiButton`)
          }
        }
      }

      // legacy UiButton variants (everywhere, counted)
      if (low === 'uibutton' || low === 'ui-button') {
        const variant = attrOf(child, 'variant')
        if (variant) {
          const values = variant.kind === 'static' ? [variant.value] : literals(variant.value)
          for (const v of values) {
            if (legacy.includes(v)) {
              legacyCounts[v] = (legacyCounts[v] ?? 0) + 1
              here('legacy-variant', `UiButton variant "${v}" is a legacy name; use primary, secondary, quiet or danger`)
            }
          }
        }
      }
      visit(child)
    }
  }
  visit(ast)
}

// ---- script imports ----
const REKA_IMPORT = /(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+|\brequire\s*\(\s*)(['"])reka-ui(?:\/[^'"]*)?\1/g
const SONNER_IMPORT = /(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+|\brequire\s*\(\s*)(['"])vue-sonner(?:\/[^'"]*)?\1/g

function checkImports(file, text, offsetLine = 0) {
  for (const m of text.matchAll(REKA_IMPORT)) {
    if (!inKit(file) && !isTest(file)) {
      add(rel(file), offsetLine + lineOf(text, m.index), 1, '-', 'reka-import',
        'reka-ui imported outside src/components/ui; use the Ui* wrapper (or ask sdev for one)')
    }
  }
  for (const m of text.matchAll(SONNER_IMPORT)) {
    add(rel(file), offsetLine + lineOf(text, m.index), 1, '-', 'vue-sonner', 'vue-sonner is removed; use toast from @/lib/toast')
  }
}

// ---- main scan ----
let legacy = DEFAULT_LEGACY
const buttonPath = join(KIT, 'UiButton.vue')
if (existsSync(buttonPath)) {
  const m = /LEGACY_VARIANTS[^=]*=\s*\{([\s\S]*?)\}/.exec(readFileSync(buttonPath, 'utf8'))
  if (m) {
    const names = [...m[1].matchAll(/^\s*(?:'([^']+)'|"([^"]+)"|([\w]+))\s*:/gm)].map((x) => x[1] ?? x[2] ?? x[3])
    if (names.length) legacy = names
  }
}
const legacyCounts = {}
const files = walk(SRC).filter((p) => /\.(vue|[cm]?[jt]sx?)$/.test(p))
for (const file of files) {
  const text = readFileSync(file, 'utf8')
  if (file.endsWith('.vue')) {
    const { descriptor, errors } = parse(text, { filename: file })
    if (errors.length) add(rel(file), 1, 1, '-', 'parse-error', `could not parse: ${errors[0].message ?? errors[0]}`)
    if (descriptor.template?.ast) checkTemplate(file, descriptor.template.ast, legacy, legacyCounts)
    for (const block of [descriptor.script, descriptor.scriptSetup]) {
      if (block) checkImports(file, block.content, block.loc.start.line - 1)
    }
  } else {
    checkImports(file, text)
  }
}

// ---- the kit itself ----
const indexText = existsSync(join(KIT, 'index.ts')) ? readFileSync(join(KIT, 'index.ts'), 'utf8') : ''
const readmeText = existsSync(join(KIT, 'README.md')) ? readFileSync(join(KIT, 'README.md'), 'utf8') : ''
const kitTests = walk(KIT).filter((p) => /\.vitest\.ts$/.test(p)).map((p) => readFileSync(p, 'utf8'))
const kitFiles = existsSync(KIT) ? readdirSync(KIT).filter((n) => /^Ui[A-Z]\w*\.vue$/.test(n)).sort() : []
for (const name of kitFiles) {
  const comp = name.replace(/\.vue$/, '')
  const file = join(KIT, name)
  const text = readFileSync(file, 'utf8')
  const { descriptor } = parse(text, { filename: file })
  const script = [descriptor.script?.content, descriptor.scriptSetup?.content].filter(Boolean).join('\n')
  const usesReka = /(?:from|import)\s*\(?\s*['"]reka-ui(?:\/[^'"]*)?['"]/.test(script)
  const usesKit = /(?:from|import)\s*\(?\s*['"](?:\.\/Ui\w+\.vue|@\/components\/ui(?:\/Ui\w+\.vue)?|\.\/index(?:\.ts)?|\.)['"]/.test(script)
  if (!usesReka && !usesKit) add(rel(file), 1, 1, `<${comp}>`, 'kit-no-reka', 'imports neither reka-ui nor another Ui* component')
  const head = text.slice(0, 4000)
  if (!/https:\/\/reka-ui\.com\/docs\//.test(head)) add(rel(file), 1, 1, `<${comp}>`, 'kit-no-header', 'header comment has no https://reka-ui.com/docs/ link')
  if (!/https:\/\/www\.w3\.org\/WAI\/ARIA\/apg\//.test(head) && !/APG:\s*none\b/.test(head)) {
    add(rel(file), 1, 1, `<${comp}>`, 'kit-no-header', "header comment has no https://www.w3.org/WAI/ARIA/apg/ link or 'APG: none (reason)'")
  }
  const word = new RegExp(`\\b${comp}\\b`)
  if (!kitTests.some((t) => word.test(t))) add(rel(file), 1, 1, `<${comp}>`, 'kit-no-vitest', `no *.vitest.ts under components/ui names ${comp}`)
  if (!new RegExp(`export\\s*\\{\\s*default\\s+as\\s+${comp}\\s*\\}\\s*from\\s*['"]\\./${comp}(?:\\.vue)?['"]`).test(indexText)) {
    add(rel(file), 1, 1, `<${comp}>`, 'kit-no-export', `components/ui/index.ts does not export ${comp}`)
  }
  if (!new RegExp(`^\\|\\s*\`${comp}\`\\s*\\|`, 'm').test(readmeText)) {
    add(rel(file), 1, 1, `<${comp}>`, 'kit-no-readme', `components/ui/README.md has no row for ${comp}`)
  }
}

// README exceptions table == exceptions.json
if (readmeText || exceptions.length) {
  const section = /^##\s+Recorded exceptions[^\n]*\n([\s\S]*?)(?=^##\s|$(?![\s\S]))/m.exec(readmeText)?.[1] ?? ''
  const rows = new Map()
  for (const line of section.split('\n')) {
    const cells = line.split('|').slice(1, -1).map((c) => c.trim())
    if (cells.length < 5 || !/^[a-z0-9]+$/.test(cells[0])) continue // ids are lower case; skips the header row
    const ticks = (c) => [...c.matchAll(/`([^`]+)`/g)].map((m) => m[1]).sort()
    rows.set(cells[0], { elements: ticks(cells[2]), files: ticks(cells[3]) })
  }
  const readmeRel = rel(join(KIT, 'README.md'))
  for (const ex of exceptions) {
    const row = rows.get(ex.id)
    const same = (a, b) => JSON.stringify([...a].sort()) === JSON.stringify([...b].sort())
    if (!row) add(readmeRel, 1, 1, '-', 'exceptions-drift', `exception "${ex.id}" is in exceptions.json but not in README.md`)
    else if (!same(row.elements, ex.elements ?? []) || !same(row.files, ex.files ?? [])) {
      add(readmeRel, 1, 1, '-', 'exceptions-drift', `exception "${ex.id}" lists different elements or files in README.md and exceptions.json`)
    }
    rows.delete(ex.id)
  }
  for (const id of rows.keys()) add(readmeRel, 1, 1, '-', 'exceptions-drift', `exception "${id}" is in README.md but not in exceptions.json`)
}

// ---- package.json and yarn.lock ----
const pkgPath = join(ROOT, 'package.json')
if (existsSync(pkgPath)) {
  const pkg = JSON.parse(readFileSync(pkgPath, 'utf8'))
  const deps = { ...pkg.dependencies, ...pkg.devDependencies, ...pkg.peerDependencies, ...pkg.optionalDependencies }
  if ('vue-sonner' in deps) add('package.json', 1, 1, '-', 'vue-sonner', 'package.json still lists vue-sonner')
  if (deps['reka-ui'] !== REKA_VERSION) {
    add('package.json', 1, 1, '-', 'reka-lock', `package.json must pin reka-ui to exactly ${REKA_VERSION} (found ${deps['reka-ui'] ?? 'none'})`)
  }
}
const lockPath = join(ROOT, 'yarn.lock')
if (existsSync(lockPath)) {
  const lock = readFileSync(lockPath, 'utf8')
  const blocks = lock.split(/\n(?=\S)/)
  const header = (b) => b.split('\n')[0]
  const reka = blocks.filter((b) => /^"?reka-ui@/.test(header(b)) || /,\s*"?reka-ui@/.test(header(b)))
  if (reka.length !== 1) {
    add('yarn.lock', 1, 1, '-', 'reka-lock', `yarn.lock has ${reka.length} reka-ui blocks; exactly one is allowed`)
  }
  for (const b of reka) {
    const v = /\n\s+version\s+"([^"]+)"/.exec(b)?.[1]
    if (v !== REKA_VERSION) add('yarn.lock', lineOf(lock, lock.indexOf(b)), 1, '-', 'reka-lock', `reka-ui resolves to ${v}; expected ${REKA_VERSION}`)
  }
} else {
  add('yarn.lock', 1, 1, '-', 'reka-lock', 'yarn.lock not found')
}

// ---- report ----
problems.sort((a, b) => a.file.localeCompare(b.file) || a.line - b.line || a.col - b.col)
const byRule = {}
for (const p of problems) byRule[p.rule] = (byRule[p.rule] ?? 0) + 1
const legacyTotal = Object.values(legacyCounts).reduce((a, n) => a + n, 0)
const result = { root: ROOT, files: files.length, kit_components: kitFiles.length, problems: problems.length, by_rule: byRule,
  legacy_variants: { total: legacyTotal, by_name: legacyCounts }, items: problems }

if (flag('--json')) {
  console.log(JSON.stringify(result, null, 2))
} else {
  for (const p of problems) console.log(`${p.file}:${p.line}:${p.col}  ${p.tag}  ${p.rule}  ${p.message}`)
  console.log('')
  console.log(`check:kit: ${files.length} files, ${kitFiles.length} kit components, ${problems.length} problem(s)`)
  for (const [rule, n] of Object.entries(byRule).sort()) console.log(`  ${rule.padEnd(18)} ${n}`)
  const names = Object.entries(legacyCounts).map(([k, n]) => `${k} ${n}`).join(', ')
  console.log(`legacy UiButton variants: ${legacyTotal}${names ? ` (${names})` : ''}`)
}
process.exit(problems.length ? 1 : 0)

// ---- self-test ----
function selfTest() {
  const base = join(HERE, '__fixtures__', 'check-ui-kit')
  const run = (dir) => spawnSync(process.execPath, [fileURLToPath(import.meta.url), '--root', join(base, dir), '--json'], { encoding: 'utf8' })
  let ok = true
  const pass = run('pass')
  const passOut = JSON.parse(pass.stdout)
  if (pass.status !== 0 || passOut.problems !== 0) {
    ok = false
    console.log(`FAIL pass fixture: exit ${pass.status}, ${passOut.problems} problem(s)`)
    for (const p of passOut.items) console.log(`  ${p.file}:${p.line} ${p.rule} ${p.message}`)
  } else console.log('ok   pass fixture: exit 0, 0 problems')
  const fail = run('fail')
  const failOut = JSON.parse(fail.stdout)
  const expected = JSON.parse(readFileSync(join(base, 'fail', 'expected.json'), 'utf8'))
  const missing = Object.entries(expected.by_rule).filter(([rule, n]) => (failOut.by_rule[rule] ?? 0) !== n)
  if (fail.status !== 1 || missing.length || failOut.legacy_variants.total !== expected.legacy_variants) {
    ok = false
    console.log(`FAIL fail fixture: exit ${fail.status}`)
    for (const [rule, n] of missing) console.log(`  ${rule}: expected ${n}, got ${failOut.by_rule[rule] ?? 0}`)
    if (failOut.legacy_variants.total !== expected.legacy_variants) {
      console.log(`  legacy variants: expected ${expected.legacy_variants}, got ${failOut.legacy_variants.total}`)
    }
  } else {
    console.log(`ok   fail fixture: exit 1, ${failOut.problems} problems, every rule caught (${Object.keys(expected.by_rule).length} rules)`)
  }
  console.log(ok ? 'check-ui-kit self-test passed' : 'check-ui-kit self-test FAILED')
  return ok ? 0 : 1
}
