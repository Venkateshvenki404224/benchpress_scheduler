import { describe, expect, it, vi } from 'vitest'
import { parentOrigin, postToParent } from './parent'

// Files read as text, the way tokens.vitest.ts does it (no @types/node in this project).
type Fs = { readFileSync(path: URL, encoding: 'utf8'): string }
const fs = (globalThis as unknown as { process: { getBuiltinModule(id: 'node:fs'): Fs } }).process.getBuiltinModule('node:fs')
const read = (rel: string) => fs.readFileSync(new URL(rel, import.meta.url), 'utf8')

function fakeWindow(opts: { framed: boolean; ancestors?: string[]; referrer?: string }) {
  const parent = { postMessage: vi.fn() }
  const win: any = {
    location: { ancestorOrigins: opts.ancestors },
    document: { referrer: opts.referrer || '' },
  }
  win.parent = opts.framed ? parent : win
  return { win: win as Window, parent }
}

describe('messages to the embedding page (SEC-08)', () => {
  it('go to the parent origin from ancestorOrigins, never to *', () => {
    const { win, parent } = fakeWindow({ framed: true, ancestors: ['https://customer.example.com'], referrer: 'https://other.example.com/x' })
    expect(postToParent({ type: 'benchpress:booked', uid: 'bk_1' }, win)).toBe(true)
    expect(parent.postMessage).toHaveBeenCalledWith({ type: 'benchpress:booked', uid: 'bk_1' }, 'https://customer.example.com')
  })

  it('fall back to the referrer origin when ancestorOrigins is missing', () => {
    const { win, parent } = fakeWindow({ framed: true, referrer: 'https://customer.example.com/pricing?x=1' })
    expect(parentOrigin(win)).toBe('https://customer.example.com')
    postToParent({ type: 'benchpress:resize', height: 400 }, win)
    expect(parent.postMessage.mock.calls[0][1]).toBe('https://customer.example.com')
  })

  it('a sandboxed parent ("null" in ancestorOrigins) falls back to the referrer origin', () => {
    const { win, parent } = fakeWindow({ framed: true, ancestors: ['null'], referrer: 'https://customer.example.com/book' })
    expect(postToParent({ type: 'benchpress:resize', height: 512 }, win)).toBe(true)
    expect(parent.postMessage).toHaveBeenCalledWith({ type: 'benchpress:resize', height: 512 }, 'https://customer.example.com')
  })

  it('send nothing when the origin is unknown or the page is not framed', () => {
    const unknown = fakeWindow({ framed: true })
    expect(postToParent({ type: 'benchpress:close' }, unknown.win)).toBe(false)
    expect(unknown.parent.postMessage).not.toHaveBeenCalled()
    const top = fakeWindow({ framed: false, referrer: 'https://customer.example.com/' })
    expect(parentOrigin(top.win)).toBeNull()
  })

  it('no guest page posts to *', async () => {
    const files = import.meta.glob(['../**/*.vue', '../**/*.ts', '!../**/*.vitest.ts'], { query: '?raw', import: 'default', eager: true })
    const offenders = Object.entries(files)
      .filter(([, src]) => /postMessage\([^)]*['"]\*['"]\s*\)/.test(String(src)))
      .map(([name]) => name)
    expect(Object.keys(files)).toContain('../components/guest/GuestShell.vue')
    expect(offenders).toEqual([])
  })
})

// T-33 (GST-05): the customer's snippet and the resize message are a contract. embed.js (plain JS on the customer's
// page) reads exactly {type: 'benchpress:resize', height} from the frame's own window and origin; GuestShell sends
// exactly that. Any change here breaks sites that already carry the snippet.
describe('embed contract (GST-05): snippet and resize message unchanged', () => {
  const embedJs = read('../../../benchpress_scheduler/public/embed.js')
  const shell = read('../components/guest/GuestShell.vue')

  it('embed.js still mounts the three snippet forms on /book/e/ links only', () => {
    expect(embedJs).toContain('var SELECTOR = "[data-benchpress-inline]";')
    expect(embedJs).toContain('querySelectorAll("[data-benchpress-popup]")')
    expect(embedJs).toContain('querySelectorAll("[data-benchpress-floating]")')
    expect(embedJs).toContain('var PATH_RE = /^\\/book\\/e\\/[A-Za-z0-9._~\\/-]+$/;')
    for (const attr of ['data-url', 'data-title', 'data-label', 'data-color', 'data-position', 'data-name', 'data-email']) {
      expect(embedJs.includes(`"${attr}"`) || embedJs.includes(`"${attr.replace('data-', '')}"`), attr).toBe(true)
    }
  })

  it('embed.js resizes only on {type: benchpress:resize, height} from the frame itself, clamped', () => {
    expect(embedJs).toContain('d.type !== "benchpress:resize"')
    expect(embedJs).toContain('ev.origin !== r.origin || ev.source !== r.frame.contentWindow')
    expect(embedJs).toContain('var h = Number(d.height);')
    expect(embedJs).toContain('h = Math.max(MIN_H, Math.min(MAX_H, Math.ceil(h)));')
    expect(embedJs).toMatch(/var MIN_H = 320;\s*var MAX_H = 5000;/)
  })

  it('GuestShell posts exactly {type, height} through postToParent, never to *', () => {
    const posts = [...shell.matchAll(/postToParent\(([^)]*)\)/g)].map((m) => m[1].trim())
    expect(posts).toEqual(["{ type: 'benchpress:resize', height }"])
    expect(shell).not.toMatch(/\.postMessage\(/)
  })
})

// T-33 (NF-PRF-01): on /book the dialogs and the zone list are fetched on demand, never with the page. Walks the
// static imports (type-only imports skipped) from each guest page through the guest components and the kit.
describe('guest pages load dialogs and the zone list on demand', () => {
  const sources = import.meta.glob(['../pages/guest/*.vue', '../components/guest/*.vue', '../components/ui/*.vue', '../components/ui/*.ts'], {
    query: '?raw',
    import: 'default',
    eager: true,
  }) as Record<string, string>
  const resolve = (from: string, spec: string, names: string): string[] => {
    if (spec === '@/components/ui') {
      return names
        .replace(/[{}]/g, '')
        .split(',')
        .map((n) => n.trim().split(/\s+as\s+/)[0].replace(/^type\s+/, ''))
        .filter((n) => /^Ui[A-Z]/.test(n))
        .map((n) => `../components/ui/${n}.vue`)
    }
    let path = spec.replace(/^@\//, '../')
    if (spec.startsWith('./')) path = from.replace(/[^/]+$/, '') + spec.slice(2)
    if (!/\.(vue|ts)$/.test(path)) path += '.ts'
    return [path]
  }
  function closure(root: string): Set<string> {
    const seen = new Set<string>()
    const stack = [root]
    while (stack.length) {
      const file = stack.pop() as string
      if (seen.has(file) || !(file in sources)) continue
      seen.add(file)
      for (const m of sources[file].matchAll(/^import\s+(?!type\b)([\s\S]*?)\s+from\s+['"]([^'"]+)['"]/gm)) {
        stack.push(...resolve(file, m[2], m[1]))
      }
    }
    return seen
  }
  const onDemand = ['CancelDialog.vue', 'BookingForm.vue', 'UiCombobox.vue', 'UiDialog.vue', 'UiAlertDialog.vue', 'UiDrawer.vue']

  for (const page of ['BookingPage', 'ManageBooking', 'HostPage', 'GuestHome']) {
    it(`${page}: no dialog and no zone list in its static imports`, () => {
      const root = `../pages/guest/${page}.vue`
      expect(Object.keys(sources)).toContain(root)
      const files = [...closure(root)]
      expect(files.length).toBeGreaterThan(0)
      expect(files.filter((f) => onDemand.some((n) => f.endsWith('/' + n)))).toEqual([])
    })
  }

  it('the walk does find a static import (self-check)', () => {
    expect([...closure('../pages/guest/BookingPage.vue')]).toContain('../components/guest/GuestShell.vue')
    expect([...closure('../components/guest/CancelDialog.vue')]).toContain('../components/ui/UiAlertDialog.vue')
  })
})
