// @vitest-environment jsdom
// main.ts sets <html lang> and dir from the boot data for every shell, as soon as it is imported.
import { afterEach, describe, expect, it, vi } from 'vitest'

// Only the start of the app is under test: the screens, routers and the data layer are stand-ins.
vi.mock('./App.vue', async () => {
  const { h } = await import('vue')
  return { default: { render: () => h('p', { id: 'started' }) } }
})
const router = vi.hoisted(() => () => ({ router: { install() {}, isReady: async () => {} } }))
vi.mock('./router.host', router)
vi.mock('./router.guest', router)
vi.mock('./router.auth', router)
vi.mock('frappe-ui', () => ({ setConfig: vi.fn() }))

async function start(sched_boot: Record<string, unknown>) {
  vi.resetModules()
  window.sched_boot = sched_boot as any
  document.documentElement.removeAttribute('lang')
  document.documentElement.removeAttribute('dir')
  document.body.innerHTML = '<div id="app"></div>'
  await import('./main')
  await vi.waitFor(() => expect(document.querySelector('#started')).not.toBeNull())
}

afterEach(() => {
  delete window.sched_boot
})

describe.each(['host', 'guest', 'auth'])('the %s shell', (kind) => {
  it.each([
    ['de', 'ltr'],
    ['ar', 'rtl'],
  ])('sets lang %s and dir %s on <html>', async (lang, dir) => {
    await start({ kind, lang })
    expect(document.documentElement.lang).toBe(lang)
    expect(document.documentElement.dir).toBe(dir)
  })
  it('reads as English, left to right, when the server sends no language', async () => {
    await start({ kind })
    expect(document.documentElement.lang).toBe('en')
    expect(document.documentElement.dir).toBe('ltr')
  })
})
