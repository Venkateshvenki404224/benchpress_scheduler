// @vitest-environment jsdom
// Issue #27: labels kept in tables are translated where they are defined, so the server's messages must be on the page
// before the module loads, as the shells' boot script puts them there. Every POT text gets a marked translation here:
// a table entry without the mark was not looked up.
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

// Read with fs: under jsdom, Vite refuses to load a file outside the frontend folder.
type Fs = { readFileSync(path: string, encoding: 'utf8'): string }
const fs = (globalThis as unknown as { process: { getBuiltinModule(id: 'node:fs'): Fs } }).process.getBuiltinModule('node:fs')
declare const __dirname: string // set by Vitest
const POT_PATH = `${__dirname}/../../benchpress_scheduler/locale/main.pot`

/** Single-line and multi-line msgid entries, enough for the labels. */
function messages(): Record<string, string> {
  const out: Record<string, string> = {}
  const pot = fs.readFileSync(POT_PATH, 'utf8')
  for (const m of pot.matchAll(/^msgid ((?:".*"\n)+)msgstr/gm)) {
    const id = [...m[1].matchAll(/^"(.*)"$/gm)].map((l) => JSON.parse(`"${l[1]}"`)).join('')
    if (id) out[id] = `«${id}»`
  }
  return out
}

beforeAll(() => {
  vi.resetModules()
  window.__messages = messages()
})
afterEach(() => {
  document.body.innerHTML = ''
})

const untranslated = (texts: (string | undefined)[]) => texts.filter((t) => t !== undefined && !t.startsWith('«'))

describe('label tables are translated when the page has messages', () => {
  it('the tours: names, blurbs and every step', async () => {
    const { TOURS } = await import('@/lib/tours')
    const tours = Object.values(TOURS)
    expect(untranslated(tours.flatMap((t) => [t.label, t.blurb, ...t.steps.flatMap((s) => [s.title, s.body, s.hint])]))).toEqual([])
    expect(TOURS.host.steps.find((s) => s.id === 'name')!.title).toBe('«Name it»')
  })

  it('the settings groups and sections', async () => {
    const { SETTINGS_GROUPS } = await import('@/lib/settings')
    expect(untranslated(SETTINGS_GROUPS.flatMap((g) => [g.label, ...g.sections.map((s) => s.label)]))).toEqual([])
  })

  it('the sidebar entries', async () => {
    const { NAV } = await import('@/lib/nav')
    expect(untranslated(NAV.map((n) => n.label))).toEqual([])
    expect(NAV.map((n) => n.path)[0]).toBe('/') // only the words change
  })

  it('the video titles and descriptions', async () => {
    const { VIDEOS } = await import('@/lib/videos')
    expect(untranslated(Object.values(VIDEOS).flatMap((v) => [v.title, v.description]))).toEqual([])
  })

  it('the page titles of the host app', async () => {
    const { router } = await import('@/router.host')
    const titles = router.getRoutes().map((r) => r.meta.title).filter(Boolean)
    expect(titles.length).toBeGreaterThan(10)
    expect(untranslated(titles)).toEqual([])
  })
})

describe('a translated table label is what people see', () => {
  it('the sidebar links', async () => {
    const { createMemoryHistory, createRouter } = await import('vue-router')
    const AppNav = (await import('@/components/shell/AppNav.vue')).default
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { render: () => null } }] })
    const w = mount(AppNav, { global: { plugins: [router] } })
    await flushPromises()
    expect(w.find('[data-testid="nav-event-types"]').text()).toBe('«Event types»')
    expect(untranslated(w.findAll('a').map((a) => a.text()))).toEqual([])
    w.unmount()
  })

  it('a video title and description on the Watch dialog trigger', async () => {
    const { VIDEOS } = await import('@/lib/videos')
    const WatchVideo = (await import('@/components/common/WatchVideo.vue')).default
    const w = mount(WatchVideo, { props: { video: 'reports' }, attachTo: document.body })
    await w.find('button').trigger('click')
    await flushPromises()
    expect(document.body.textContent).toContain(VIDEOS.reports.title)
    expect(VIDEOS.reports.title).toBe('«Reports»')
    w.unmount()
  })
})
