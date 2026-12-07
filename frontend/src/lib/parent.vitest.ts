import { describe, expect, it, vi } from 'vitest'
import { parentOrigin, postToParent } from './parent'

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
