// Issue #27: text reaches a translator only if Frappe's extractor put it in locale/main.pot. This reads the app's
// sources with the TypeScript and Vue parsers, so it sees every literal __() really gets at run time, and fails for
// one the POT does not hold: never regenerated, or written so that Frappe cannot read it (an escaped apostrophe or a
// template string in a .vue file, a __() nested in another, which Frappe reads as its context).
import { describe, expect, it } from 'vitest'
import ts from 'typescript'
import { parse } from 'vue/compiler-sfc'
import swatches from '../../benchpress_scheduler/design/swatches.json'
import POT from '../../benchpress_scheduler/locale/main.pot?raw'

const SOURCES = import.meta.glob(
  ['./**/*.{vue,ts}', '!./**/*.vitest.ts', '!./**/*.test.ts', '!./**/*.spec.ts', '!./**/__tests__/**', '!./**/*.d.ts',
    '!./test-setup.ts'],
  { query: '?raw', import: 'default', eager: true },
) as Record<string, string>

const REGENERATE = 'Run in the frappe-bench folder: bench generate-pot-file --app benchpress_scheduler'

// Files whose label tables are plain data: text in these properties is shown to people, so it is marked where defined.
const TABLES = [
  'lib/tours.ts', 'lib/settings.ts', 'lib/nav.ts', 'lib/videos.ts', 'router.host.ts', 'router.guest.ts', 'router.auth.ts',
  'components/host/OnboardingChecklist.vue', 'components/host/integrations/state.ts',
  'components/host/integrations/JobLogTable.vue', 'components/host/assignment/RuleEditor.vue', 'pages/host/EmailSettings.vue',
]
const TABLE_KEYS = ['label', 'title', 'body', 'hint', 'blurb', 'description', 'open', 'help', 'linkLabel']

/** One lookup key: the context, when the call gives one, then the text. */
const key = (text: string, context = '') => `${context}\u0004${text}`

/** The (msgctxt, msgid) pairs of a POT file, with its multi-line strings joined and escapes read. */
function potKeys(pot: string): Set<string> {
  const unescape = (s: string) => s.replace(/\\(.)/g, (_, c) => (c === 'n' ? '\n' : c === 't' ? '\t' : c === 'r' ? '\r' : c))
  const keys = new Set<string>()
  for (const block of pot.split(/\r?\n\s*\n/)) {
    const fields: Record<string, string> = {}
    let field = ''
    for (const line of block.split(/\r?\n/)) {
      const m = /^(?:(msgctxt|msgid|msgid_plural|msgstr(?:\[\d+\])?)\s+)?"(.*)"\s*$/.exec(line)
      if (!m) continue
      if (m[1]) field = m[1]
      fields[field] = (fields[field] ?? '') + unescape(m[2])
    }
    if (fields.msgid) keys.add(key(fields.msgid, fields.msgctxt))
  }
  return keys
}

interface Found {
  line: number
  text: string
  context?: string
}
interface Problem {
  line: number
  text: string
}
interface Read {
  marked: Found[]
  /** __() of a template string with ${}: it can never be in the POT. */
  built: Problem[]
  /** A form of plural() that is not a __() of a literal. */
  plural: Problem[]
  /** Text in a label table with no __(). */
  bare: Problem[]
}

const unwrap = (n: ts.Expression): ts.Expression =>
  ts.isParenthesizedExpression(n) || ts.isAsExpression(n) || ts.isNonNullExpression(n) || ts.isSatisfiesExpression(n) ? unwrap(n.expression) : n

/** The literal texts an expression can give: a literal, literals joined by +, or either side of ?:, || and ??. */
function literals(node: ts.Expression): string[] {
  const n = unwrap(node)
  if (ts.isStringLiteralLike(n)) return [n.text]
  if (ts.isConditionalExpression(n)) return [...literals(n.whenTrue), ...literals(n.whenFalse)]
  if (ts.isBinaryExpression(n)) {
    const op = n.operatorToken.kind
    if (op === ts.SyntaxKind.BarBarToken || op === ts.SyntaxKind.QuestionQuestionToken) return [...literals(n.left), ...literals(n.right)]
    if (op === ts.SyntaxKind.PlusToken) {
      const [a, b] = [literals(n.left), literals(n.right)]
      return a.length === 1 && b.length === 1 ? [a[0] + b[0]] : []
    }
  }
  return []
}

const isCall = (n: ts.Node, name: string): n is ts.CallExpression => ts.isCallExpression(n) && ts.isIdentifier(n.expression) && n.expression.text === name

/** plural() takes forms that are already translated: __('...'), or a choice between two of them. */
function isMarked(node: ts.Expression): boolean {
  const n = unwrap(node)
  if (ts.isConditionalExpression(n)) return isMarked(n.whenTrue) && isMarked(n.whenFalse)
  return isCall(n, '__') && !!n.arguments[0] && literals(n.arguments[0]).length > 0
}

function readScript(code: string, firstLine: number, table: boolean, out: Read, isExpression = false) {
  const parsed = (text: string) => ts.createSourceFile('x.ts', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS)
  // A template expression such as `{ a: __('x') }` is a block unless it is in brackets; `a(); b()` is not one expression.
  let sf = parsed(isExpression ? `(${code})` : code)
  if (isExpression && (sf as unknown as { parseDiagnostics: unknown[] }).parseDiagnostics.length) sf = parsed(code)
  const lineOf = (n: ts.Node) => firstLine + sf.getLineAndCharacterOfPosition(n.getStart(sf)).line
  const visit = (n: ts.Node) => {
    if (isCall(n, '__') && n.arguments[0]) {
      const first = unwrap(n.arguments[0])
      const context = n.arguments[2] ? literals(n.arguments[2])[0] : undefined
      if (ts.isTemplateExpression(first)) out.built.push({ line: lineOf(first), text: first.getText(sf) })
      else for (const text of literals(first)) out.marked.push({ line: lineOf(n.arguments[0]), text, context })
    }
    if (isCall(n, 'plural')) {
      for (const form of n.arguments.slice(1, 3)) if (!isMarked(form)) out.plural.push({ line: lineOf(form), text: form.getText(sf) })
    }
    if (table && ts.isPropertyAssignment(n) && TABLE_KEYS.includes(n.name.getText(sf))) {
      for (const text of literals(n.initializer)) {
        const value = unwrap(n.initializer)
        if (!isCall(value, '__') && /[a-zA-Z]/.test(text) && !text.startsWith('[')) // '[' starts a CSS selector
          out.bare.push({ line: lineOf(value), text })
      }
    }
    // const EVENT: Record<string, string> = { created: 'Booking created' }: any key, so only text that starts like a label
    if (table && ts.isVariableDeclaration(n) && n.type?.getText(sf) === 'Record<string, string>' && n.initializer && ts.isObjectLiteralExpression(n.initializer)) {
      for (const p of n.initializer.properties) {
        if (!ts.isPropertyAssignment(p) || TABLE_KEYS.includes(p.name.getText(sf))) continue
        for (const text of literals(p.initializer)) if (/^[A-Z][a-z]/.test(text)) out.bare.push({ line: lineOf(p), text })
      }
    }
    ts.forEachChild(n, visit)
  }
  visit(sf)
}

function read(file: string, source: string): Read {
  const out: Read = { marked: [], built: [], plural: [], bare: [] }
  const table = TABLES.includes(file)
  if (!file.endsWith('.vue')) {
    readScript(source, 1, table, out)
    return out
  }
  const { descriptor, errors } = parse(source, { filename: file })
  if (errors.length) throw new Error(`${file}: ${errors[0].message}`)
  for (const block of [descriptor.script, descriptor.scriptSetup]) {
    if (block) readScript(block.content, block.loc.start.line, table, out)
  }
  const expression = (exp: any) => {
    if (exp?.content && !exp.isStatic) readScript(exp.content, exp.loc.start.line, false, out, true)
  }
  const walk = (node: any) => {
    if (node.type === 5) expression(node.content) // {{ }}
    for (const prop of node.props ?? []) {
      if (prop.type !== 7) continue // only bound attributes and directives hold code
      expression(prop.exp)
      expression(prop.arg)
    }
    for (const child of node.children ?? []) walk(child)
  }
  if (descriptor.template?.ast) walk(descriptor.template.ast)
  return out
}

/** Frappe drops a text with no letter outside {0}, {1}, ... */
const translatable = (text: string) => /[a-zA-Z]/.test(text.replace(/\{\d+\}/g, ''))

const at = (file: string, line: number, text: string) => `${file}:${line}  ${JSON.stringify(text)}`

function missing(file: string, found: Found[], keys: Set<string>): string[] {
  return found
    .filter((f) => translatable(f.text) && !keys.has(key(f.text, f.context)))
    .map((f) => at(file, f.line, f.text) + (f.context ? ` (context ${JSON.stringify(f.context)})` : ''))
}

const FILES = Object.entries(SOURCES).map(([path, source]) => {
  const file = path.replace(/^\.\//, '')
  return { file, ...read(file, source) }
})
const problems = (kind: 'built' | 'plural' | 'bare') => FILES.flatMap((f) => f[kind].map((p) => at(f.file, p.line, p.text)))

describe('the guard reads what it should', () => {
  const texts = (file: string, source: string) => read(file, source).marked.map((m) => m.text)

  it('reads a .vue file: every quoting style, escapes, calls over several lines and nested calls', () => {
    const vue = `<script setup lang="ts">
const a = __('It\\'s here')
const b = __(
  "Say \\"hi\\"",
)
const c = __(\`Back tick\`)
const d = __('Joined ' + 'text')
const e = __(ok ? 'Yes' : 'No')
</script>
<template>
  <p :title="__('Bound')" @click="go(__('Clicked'))">{{ __('Hi {0}', [__('Inner')]) }}</p>
  <p :class="{ on: true }" :aria-label="__(&quot;Entity&quot;)">__('plain text is not a call')</p>
  <p v-for="x in [__('Looped')]" :key="x">
    {{
      __('Third line')
    }}
  </p>
</template>`
    expect(texts('x.vue', vue)).toEqual(["It's here", 'Say "hi"', 'Back tick', 'Joined text', 'Yes', 'No', 'Bound', 'Clicked', 'Hi {0}', 'Inner', 'Entity', 'Looped', 'Third line'])
    const found = read('x.vue', vue).marked
    expect(found.find((f) => f.text === 'It\'s here')!.line).toBe(2)
    expect(found.find((f) => f.text === 'Third line')!.line).toBe(15)
  })

  it('reads a context, and reports a template string with a value in it', () => {
    const out = read('x.ts', "__('Book', null, 'verb'); __(`Hi ${name}`); __(label)")
    expect(out.marked).toEqual([{ line: 1, text: 'Book', context: 'verb' }])
    expect(out.built.map((p) => p.text)).toEqual(['`Hi ${name}`'])
  })

  it('reads a POT: multi-line strings, escapes and contexts', () => {
    const pot = 'msgid ""\nmsgstr "Project-Id-Version: x\\n"\n\n#: a.ts:1\nmsgid ""\n"A long "\n"line \\"quoted\\" \\\\ end"\nmsgstr ""\n\nmsgctxt "verb"\nmsgid "Book"\nmsgstr ""\n'
    expect([...potKeys(pot)]).toEqual([key('A long line "quoted" \\ end'), key('Book', 'verb')])
  })

  it('names the file, line and text of a string the POT lacks, and skips what Frappe drops', () => {
    const keys = potKeys('msgid "Save"\nmsgstr ""\n')
    const { marked } = read('a.ts', "__('Save')\n__('{0}: {1}')\n__('Gone')\n__('Save', null, 'verb')")
    expect(missing('a.ts', marked, keys)).toEqual(['a.ts:3  "Gone"', 'a.ts:4  "Save" (context "verb")'])
  })

  it('reports a plural() form or a table label without __()', () => {
    const bad = read('lib/nav.ts', "plural(n, '{0} a', __('{0} as')); const x = { label: 'Bare', icon: 'lucide-x', title: __('Marked') }")
    expect(bad.plural.map((p) => p.text)).toEqual(["'{0} a'"])
    expect(bad.bare.map((p) => p.text)).toEqual(['Bare'])
    const table = read('lib/nav.ts', "const E: Record<string, string> = { a: 'Bare text', b: __('Marked'), c: 'lucide-x', title: 'Once' }")
    expect(table.bare.map((p) => p.text)).toEqual(['Bare text', 'Once'])
  })
})

describe('every text of the app can be translated', () => {
  it('reads the sources, the label tables and the POT', () => {
    for (const file of TABLES.filter((f) => !/router\.(guest|auth)/.test(f))) expect(FILES.map((f) => f.file)).toContain(file)
    expect(FILES.flatMap((f) => f.marked).length).toBeGreaterThan(1500)
    expect(potKeys(POT).size).toBeGreaterThan(1500)
  })

  it('every literal passed to __() is in locale/main.pot', () => {
    const keys = potKeys(POT)
    const lost = FILES.flatMap((f) => missing(f.file, f.marked, keys))
    expect(
      lost,
      `${lost.length} text(s) are not in benchpress_scheduler/locale/main.pot. ${REGENERATE}\n` +
        'Still missing after that? Frappe cannot read it in a .vue file: use double quotes instead of \\\', and move a ' +
        `template string or a nested __() to <script setup>.\n${lost.join('\n')}\n`,
    ).toEqual([])
  })

  it('no __() gets a template string with a value in it', () => {
    expect(problems('built'), 'Use placeholders: __(\'Hi {0}\', [name])').toEqual([])
  })

  it('plural() gets both forms through __()', () => {
    expect(problems('plural'), "Write plural(n, __('{0} booking'), __('{0} bookings'))").toEqual([])
  })

  it('every colour of swatches.json has a marked name', () => {
    const marked = read('x.vue', SOURCES['./components/ui/UiColorField.vue']).marked.map((m) => m.text)
    const labels = Object.values(swatches).flat().map((s) => (s as { label?: string }).label).filter(Boolean)
    expect(labels.length).toBeGreaterThan(5)
    expect(labels.filter((l) => !marked.includes(l!))).toEqual([])
  })

  it('label tables hold no unmarked text', () => {
    expect(problems('bare'), 'Wrap the text in __() where it is defined').toEqual([])
  })
})
