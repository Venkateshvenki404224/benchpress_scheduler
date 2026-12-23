// What the source guards (pot-guard, locale-guard) share: the app's sources, and a .vue or .ts file as the pieces of
// code in it. It lives under __tests__/, which the guards, check:design, check:kit and Vitest's include all treat as
// test code.
import ts from 'typescript'
import { parse } from 'vue/compiler-sfc'

const FOUND = import.meta.glob(
  ['../**/*.{vue,ts}', '!../**/*.vitest.ts', '!../**/*.test.ts', '!../**/*.spec.ts', '!../**/__tests__/**', '!../**/*.d.ts',
    '!../test-setup.ts'],
  { query: '?raw', import: 'default', eager: true },
) as Record<string, string>

/** Source text by path from src/, such as 'lib/when.ts'. */
export const SOURCES: Record<string, string> = Object.fromEntries(Object.entries(FOUND).map(([path, source]) => [path.replace(/^\.\.\//, ''), source]))

export const unwrap = (n: ts.Expression): ts.Expression =>
  ts.isParenthesizedExpression(n) || ts.isAsExpression(n) || ts.isNonNullExpression(n) || ts.isSatisfiesExpression(n) ? unwrap(n.expression) : n

export interface Block {
  code: string
  /** The line of the file it starts on. */
  line: number
  /** From the template: a bound attribute, directive or {{ }}. */
  isExpression: boolean
}

/** The script blocks of a file first, then every expression of its template. A .ts file is one block. */
export function codeBlocks(file: string, source: string): Block[] {
  if (!file.endsWith('.vue')) return [{ code: source, line: 1, isExpression: false }]
  const { descriptor, errors } = parse(source, { filename: file })
  if (errors.length) throw new Error(`${file}: ${errors[0].message}`)
  const blocks: Block[] = []
  for (const b of [descriptor.script, descriptor.scriptSetup]) {
    if (b) blocks.push({ code: b.content, line: b.loc.start.line, isExpression: false })
  }
  const expression = (exp: any) => {
    if (exp?.content && !exp.isStatic) blocks.push({ code: exp.content, line: exp.loc.start.line, isExpression: true })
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
  return blocks
}

export function parseBlock({ code, isExpression }: Block): ts.SourceFile {
  const parsed = (text: string) => ts.createSourceFile('x.ts', text, ts.ScriptTarget.Latest, true, ts.ScriptKind.TS)
  // A template expression such as `{ a: __('x') }` is a block unless it is in brackets; `a(); b()` is not one expression.
  const sf = parsed(isExpression ? `(${code})` : code)
  if (isExpression && (sf as unknown as { parseDiagnostics: unknown[] }).parseDiagnostics.length) return parsed(code)
  return sf
}
