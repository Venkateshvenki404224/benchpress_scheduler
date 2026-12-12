#!/usr/bin/env node
// check-bundle.mjs: the bundle budget (plan 40 T-14; 31 §2.6; REQ M8, NF-PRF-01; D2, D11).
//
// Two parts in one file, so the method and the budgets live in one place:
//   1. bundleReport(): a Vite plugin (vite.config.ts) that, after every `vite build`, writes
//      frontend/.reports/bundle.json from Rollup's chunk graph: for each closure below, the static-import closure of
//      its root modules (a chunk's `imports`, never its dynamic imports) with each file gzipped at level 9 and summed,
//      plus the CSS those chunks import. The same method as R1 §9 and qa/tools/bundle_size.mjs; 1 kB = 1000 bytes.
//      The report also keeps the previous build's numbers and lists any chunk that still carries vue-sonner.
//   2. The check (`yarn check:bundle`, after `yarn build`): reads the report, prints before (main at aed3158, before
//      the redesign), the previous build and now, and exits 1 when a closure is over its budget, when a built chunk
//      carries vue-sonner (`data-sonner`), or when the report is missing or names a root it could not find.
//
// Budgets (gzip): guest booking closure JS <= 150 kB and CSS <= 30 kB; host dashboard closure JS <= 115 kB.
//
// Usage: node scripts/check-bundle.mjs [--report <bundle.json>] [--json] [--self-test]
import { readFileSync, writeFileSync, mkdirSync, mkdtempSync, rmSync, existsSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join, dirname, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { gzipSync } from 'node:zlib'
import { spawnSync } from 'node:child_process'

const HERE = dirname(fileURLToPath(import.meta.url))
export const REPORT_PATH = join(HERE, '..', '.reports', 'bundle.json')

// Roots are source modules (relative to frontend/); a root's chunk is the chunk that holds the module.
export const CLOSURES = {
  entry: { label: 'entry only', roots: ['@entry'] },
  guest_booking: { label: 'guest booking (entry + router.guest + BookingPage)',
    roots: ['@entry', 'src/router.guest.ts', 'src/pages/guest/BookingPage.vue'] },
  host_dashboard: { label: 'host dashboard (entry + router.host + Dashboard)',
    roots: ['@entry', 'src/router.host.ts', 'src/pages/host/Dashboard.vue'] },
}
export const BUDGETS_KB = {
  guest_booking: { js: 150, css: 30 },
  host_dashboard: { js: 115 },
}
// Before the redesign: the committed build of main at aed3158, measured with qa/tools/bundle_size.mjs (same method)
// on `git archive aed3158 benchpress_scheduler/public/frontend` by T-14 on 2026-12-11.
export const BEFORE = {
  label: 'aed3158 (main, before the redesign)',
  closures: {
    entry: { js_kb: 84.0, css_kb: 23.4 },
    guest_booking: { js_kb: 141.7, css_kb: 23.4 },
    host_dashboard: { js_kb: 101.8, css_kb: 23.4 },
  },
}

const kb = (bytes) => Math.round(bytes / 100) / 10
const gz = (data) => gzipSync(typeof data === 'string' ? Buffer.from(data) : data, { level: 9 }).length

// ---- 1. the Vite plugin ----
export function bundleReport({ root = join(HERE, '..'), outFile = REPORT_PATH } = {}) {
  const norm = (p) => p.split('\\').join('/')
  const rootAbs = norm(resolve(root))
  return {
    name: 'sched-bundle-report',
    apply: 'build',
    enforce: 'post',
    writeBundle(options, bundle) {
      // Measure the files as written (what is served); fall back to the in-memory code when there is no file.
      const shipped = (f) => {
        const onDisk = options?.dir ? join(options.dir, f.fileName) : null
        if (onDisk && existsSync(onDisk)) return readFileSync(onDisk)
        return f.type === 'chunk' ? f.code : f.source
      }
      const chunks = Object.values(bundle).filter((f) => f.type === 'chunk')
      const entry = chunks.find((c) => c.isEntry)
      const holder = (mod) => {
        if (mod === '@entry') return entry
        const abs = `${rootAbs}/${mod}`
        return chunks.find((c) => norm(c.facadeModuleId ?? '') === abs) ??
          chunks.find((c) => (c.moduleIds ?? Object.keys(c.modules ?? {})).some((id) => norm(id) === abs))
      }
      const closures = {}
      const missing = []
      for (const [name, def] of Object.entries(CLOSURES)) {
        const seen = new Set()
        const stack = []
        for (const mod of def.roots) {
          const c = holder(mod)
          if (c) stack.push(c.fileName)
          else missing.push(`${name}: ${mod}`)
        }
        while (stack.length) {
          const f = stack.pop()
          if (seen.has(f)) continue
          seen.add(f)
          for (const dep of bundle[f]?.imports ?? []) stack.push(dep)
        }
        const css = new Set()
        for (const f of seen) for (const c of bundle[f]?.viteMetadata?.importedCss ?? []) css.add(c)
        const jsBytes = [...seen].reduce((a, f) => a + gz(shipped(bundle[f])), 0)
        const cssBytes = [...css].reduce((a, f) => a + (bundle[f] ? gz(shipped(bundle[f])) : 0), 0)
        closures[name] = { label: def.label, js_bytes: jsBytes, css_bytes: cssBytes, js_kb: kb(jsBytes), css_kb: kb(cssBytes),
          js_files: [...seen].sort(), css_files: [...css].sort() }
      }
      const sonner = Object.values(bundle)
        .filter((f) => (f.type === 'chunk' ? f.code : String(f.source ?? '')).includes('data-sonner'))
        .map((f) => f.fileName)
      let previous = null
      if (existsSync(outFile)) {
        try {
          const old = JSON.parse(readFileSync(outFile, 'utf8'))
          previous = { generated: old.generated, closures: Object.fromEntries(Object.entries(old.closures ?? {})
            .map(([k, v]) => [k, { js_kb: v.js_kb, css_kb: v.css_kb }])) }
        } catch { previous = null }
      }
      const report = { generated: new Date().toISOString(), method: 'static-import closure, gzip level 9 per file, 1 kB = 1000 bytes',
        budgets_kb: BUDGETS_KB, before: BEFORE, previous, closures, missing_roots: missing, sonner_files: sonner,
        total_js_kb: kb(chunks.reduce((a, c) => a + gz(shipped(c)), 0)) }
      mkdirSync(dirname(outFile), { recursive: true })
      writeFileSync(outFile, JSON.stringify(report, null, 2) + '\n')
    },
  }
}

// ---- 2. the check ----
export function evaluate(report) {
  const problems = []
  if (!report || typeof report !== 'object' || !report.closures) return { problems: ['the report has no closures'], rows: [] }
  for (const m of report.missing_roots ?? []) problems.push(`root not found in the build: ${m}`)
  for (const f of report.sonner_files ?? []) problems.push(`${f} carries vue-sonner (data-sonner); toasts are Reka Toast now`)
  const rows = []
  for (const [name, def] of Object.entries(CLOSURES)) {
    const now = report.closures[name]
    if (!now) { problems.push(`closure ${name} missing from the report`); continue }
    for (const kind of ['js', 'css']) {
      const budget = report.budgets_kb?.[name]?.[kind] ?? BUDGETS_KB[name]?.[kind]
      const value = now[`${kind}_kb`]
      const over = budget !== undefined && value > budget
      if (over) problems.push(`${def.label} ${kind.toUpperCase()} is ${value} kB gzip, over the ${budget} kB budget`)
      rows.push({ closure: def.label, kind, before: report.before?.closures?.[name]?.[`${kind}_kb`] ?? null,
        previous: report.previous?.closures?.[name]?.[`${kind}_kb`] ?? null, now: value, budget: budget ?? null,
        result: budget === undefined ? '-' : over ? 'OVER' : 'ok' })
    }
  }
  return { problems, rows }
}

function main() {
  const args = process.argv.slice(2)
  if (args.includes('--self-test')) return selfTest()
  const i = args.indexOf('--report')
  const path = resolve(i >= 0 ? args[i + 1] : REPORT_PATH)
  if (!existsSync(path)) {
    console.log(`check:bundle: no report at ${path}; run yarn build first (the Vite plugin writes it)`)
    return 1
  }
  let report
  try { report = JSON.parse(readFileSync(path, 'utf8')) } catch (e) {
    console.log(`check:bundle: ${path} does not parse: ${e.message}`)
    return 1
  }
  const { problems, rows } = evaluate(report)
  if (args.includes('--json')) {
    console.log(JSON.stringify({ report: path, generated: report.generated, problems, rows }, null, 2))
    return problems.length ? 1 : 0
  }
  const cell = (v) => (v === null || v === undefined ? '-' : `${Number(v).toFixed(1)}`)
  console.log(`check:bundle: ${path} (built ${report.generated})`)
  console.log(`before = ${report.before?.label ?? '-'}; previous = the build before this one (${report.previous?.generated ?? 'none'})`)
  console.log('')
  console.log(`${'closure'.padEnd(52)} ${'kind'.padEnd(4)} ${'before'.padStart(7)} ${'prev'.padStart(7)} ${'now'.padStart(7)} ${'budget'.padStart(7)}  result`)
  for (const r of rows) {
    console.log(`${r.closure.padEnd(52)} ${r.kind.padEnd(4)} ${cell(r.before).padStart(7)} ${cell(r.previous).padStart(7)} ${cell(r.now).padStart(7)} ${cell(r.budget).padStart(7)}  ${r.result}`)
  }
  console.log(`(kB gzip, 1 kB = 1000 bytes; all JS chunks together: ${report.total_js_kb ?? '-'} kB)`)
  console.log('')
  if (problems.length) {
    for (const p of problems) console.log(`FAIL ${p}`)
    return 1
  }
  console.log('check:bundle: every closure is within its budget; no chunk carries vue-sonner')
  return 0
}

function selfTest() {
  const base = join(HERE, '__fixtures__', 'check-bundle')
  const run = (name) => spawnSync(process.execPath, [fileURLToPath(import.meta.url), '--report', join(base, name), '--json'], { encoding: 'utf8' })
  let ok = true
  const pass = run('pass.json')
  if (pass.status !== 0) { ok = false; console.log(`FAIL pass fixture: exit ${pass.status}\n${pass.stdout}`) } else console.log('ok   pass fixture: exit 0, within budget')
  const fail = run('fail.json')
  const out = JSON.parse(fail.stdout)
  const expected = JSON.parse(readFileSync(join(base, 'fail.expected.json'), 'utf8')).problems
  const same = JSON.stringify(out.problems) === JSON.stringify(expected)
  if (fail.status !== 1 || !same) {
    ok = false
    console.log(`FAIL fail fixture: exit ${fail.status}\n  expected ${JSON.stringify(expected, null, 1)}\n  got ${JSON.stringify(out.problems, null, 1)}`)
  } else console.log(`ok   fail fixture: exit 1, ${out.problems.length} problems (guest JS, guest CSS, host JS, vue-sonner, missing root)`)
  // The plugin itself, on a small fake Rollup bundle: closure, gzip and CSS.
  const tmpDir = mkdtempSync(join(tmpdir(), 'check-bundle-'))
  const tmp = join(tmpDir, 'bundle.json')
  const plugin = bundleReport({ root: '/fe', outFile: tmp })
  const code = (s) => s.repeat(50)
  plugin.writeBundle({}, {
    'index.js': { type: 'chunk', fileName: 'index.js', isEntry: true, facadeModuleId: '/fe/src/main.ts', imports: ['shared.js'], code: code('entry;'), viteMetadata: { importedCss: new Set(['index.css']) } },
    'shared.js': { type: 'chunk', fileName: 'shared.js', imports: [], code: code('shared;'), viteMetadata: { importedCss: new Set() } },
    'router.guest.js': { type: 'chunk', fileName: 'router.guest.js', facadeModuleId: '/fe/src/router.guest.ts', imports: ['shared.js'], dynamicImports: ['BookingPage.js'], code: code('guest;'), viteMetadata: { importedCss: new Set() } },
    'BookingPage.js': { type: 'chunk', fileName: 'BookingPage.js', facadeModuleId: '/fe/src/pages/guest/BookingPage.vue', imports: [], code: code('booking;'), viteMetadata: { importedCss: new Set(['BookingPage.css']) } },
    'router.host.js': { type: 'chunk', fileName: 'router.host.js', moduleIds: ['/fe/src/router.host.ts', '/fe/src/pages/host/Dashboard.vue'], imports: [], code: code('host;'), viteMetadata: { importedCss: new Set() } },
    'Lazy.js': { type: 'chunk', fileName: 'Lazy.js', imports: [], code: code('lazy;'), viteMetadata: { importedCss: new Set() } },
    'index.css': { type: 'asset', fileName: 'index.css', source: code('a{}') },
    'BookingPage.css': { type: 'asset', fileName: 'BookingPage.css', source: code('b{}') },
  })
  const r = JSON.parse(readFileSync(tmp, 'utf8'))
  rmSync(tmpDir, { recursive: true, force: true })
  const want = { entry: ['index.js', 'shared.js'], guest_booking: ['BookingPage.js', 'index.js', 'router.guest.js', 'shared.js'],
    host_dashboard: ['index.js', 'router.host.js', 'shared.js'] }
  const pluginOk = Object.entries(want).every(([k, files]) => JSON.stringify(r.closures[k].js_files) === JSON.stringify(files)) &&
    JSON.stringify(r.closures.guest_booking.css_files) === JSON.stringify(['BookingPage.css', 'index.css']) &&
    r.closures.entry.js_bytes === gz(code('entry;')) + gz(code('shared;')) && r.missing_roots.length === 0
  if (!pluginOk) { ok = false; console.log(`FAIL plugin: ${JSON.stringify(r.closures, null, 1)}`) } else console.log('ok   plugin: static closures (no dynamic imports), CSS and gzip sizes as expected')
  console.log(ok ? 'check-bundle self-test passed' : 'check-bundle self-test FAILED')
  return ok ? 0 : 1
}

// Run as a script, not when vite.config.ts imports the plugin.
if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) process.exit(main())
