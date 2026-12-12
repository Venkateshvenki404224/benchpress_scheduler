// @vitest-environment jsdom
// T-25 shell: labelled navigation with the admin group only for admins, the drawer below 1024 px (focus on the current
// screen, Tab kept inside, Escape closes, focus back on the menu button), and no width motion anywhere in the shell.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, h } from 'vue'

const env = vi.hoisted(() => ({ wide: false, admin: false, noHost: false }))
vi.hoisted(() => {
  window.matchMedia = ((q: string) => ({
    matches: q.includes('min-width: 1024px') ? env.wide : false,
    media: q,
    addEventListener() {},
    removeEventListener() {},
    addListener() {},
    removeListener() {},
    onchange: null,
    dispatchEvent: () => false,
  })) as unknown as typeof window.matchMedia
})

vi.mock('@/stores/apps', () => ({ apps: { list: [], loaded: true }, loadApps: () => Promise.resolve() }))
vi.mock('@/stores/session', async (orig) => {
  const real = (await orig()) as Record<string, unknown>
  // The person takes bookings (a host profile) unless a test says otherwise: Availability is only shown then.
  const session = real.session as Record<string, unknown>
  Object.defineProperty(session, 'host', { configurable: true, get: () => (env.noHost ? null : { slug: 'demo-host1' }) })
  return { ...real, session, isAdmin: () => env.admin, isSystemManager: () => false, roleName: () => (env.admin ? 'Scheduler Admin' : 'Scheduler Host') }
})

const Page = defineComponent({ render: () => h('h1', 'Page') })
function makeRouter() {
  const routes = ['/', '/event-types', '/bookings', '/availability', '/teams', '/reports', '/integrations', '/settings', '/people', '/branding', '/workspace'].map(
    (path) => ({ path, component: Page, meta: { section: path === '/' ? 'dashboard' : path.slice(1), title: 'Page' } }),
  )
  return createRouter({ history: createMemoryHistory(), routes })
}

async function mountShell(path = '/bookings') {
  const { layout } = await import('@/stores/layout')
  layout.lg = env.wide
  layout.navOpen = false
  const AppShell = (await import('../AppShell.vue')).default
  const router = makeRouter()
  router.push(path)
  await router.isReady()
  const w = mount(AppShell, { attachTo: document.body, global: { plugins: [router] }, slots: { default: () => h(Page) } })
  await flushPromises()
  return { w, router, layout }
}

const until = async <T>(get: () => T | null | undefined | false, ms = 1500): Promise<T> => {
  const end = Date.now() + ms
  for (;;) {
    const v = get()
    if (v) return v as T
    if (Date.now() > end) throw new Error('until: timed out')
    await new Promise((r) => setTimeout(r, 10))
  }
}
const q = <T extends Element = HTMLElement>(sel: string) => document.body.querySelector<T>(sel)
const press = (key: string, target: EventTarget, init: KeyboardEventInit = {}) =>
  target.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true, ...init }))

beforeEach(() => {
  env.wide = true
  env.admin = false
  env.noHost = false
})
afterEach(() => {
  document.body.innerHTML = ''
})

describe('AppSidebar (1024 px and wider)', () => {
  it('a host sees every own screen with an icon and a text label, and no admin group', async () => {
    const { w } = await mountShell()
    const links = [...document.querySelectorAll<HTMLElement>('[data-testid="sidebar"] nav a')]
    expect(links.map((a) => a.textContent!.trim())).toEqual(['Dashboard', 'Event types', 'Bookings', 'Availability', 'Teams', 'Reports'])
    for (const a of links) {
      expect(a.querySelector('span[aria-hidden="true"][class*="lucide-"]')).not.toBeNull()
      expect(a.className).not.toContain('underline decoration')
    }
    expect(q('[data-testid="nav-group-admin"]')).toBeNull()
    for (const id of ['nav-people', 'nav-branding', 'nav-workspace']) expect(q(`[data-testid="${id}"]`)).toBeNull()
    expect(q('[data-testid="nav-bookings"]')!.getAttribute('aria-current')).toBe('page')
    expect(q('[data-testid="sidebar-toggle"]')).toBeNull()
    expect(q('[data-testid="theme-toggle"]')).not.toBeNull()
    w.unmount()
  })

  it('an admin gets the same screens: People, Branding and Workspace open in the Settings dialog (owner, 11 Dec 2026)', async () => {
    env.admin = true
    const { w } = await mountShell()
    const links = [...document.querySelectorAll<HTMLElement>('[data-testid="sidebar"] nav a')]
    expect(links.map((a) => a.textContent!.trim())).toEqual(['Dashboard', 'Event types', 'Bookings', 'Availability', 'Teams', 'Reports'])
    expect(q('[data-testid="nav-group-admin"]')).toBeNull()
    w.unmount()
  })

  it('an admin who takes no bookings does not see Availability (owner, 12 Dec 2026)', async () => {
    env.admin = true
    env.noHost = true
    const { w } = await mountShell()
    const links = [...document.querySelectorAll<HTMLElement>('[data-testid="sidebar"] nav a')]
    expect(links.map((a) => a.textContent!.trim())).toEqual(['Dashboard', 'Event types', 'Bookings', 'Teams', 'Reports'])
    w.unmount()
  })

  it('the brand head is one link to the dashboard named "{0} home"', async () => {
    const { w } = await mountShell()
    const home = q('[data-testid="brand-home"]')!
    expect(home.tagName).toBe('A')
    expect(home.getAttribute('aria-label')).toMatch(/ home$/)
    expect(home.querySelector('[data-testid="brand-name"]')!.textContent!.trim()).not.toBe('')
    w.unmount()
  })
})

describe('navigation drawer (below 1024 px)', () => {
  it('opens from the menu button, focuses the current screen, keeps Tab inside, closes on Escape, focus back', async () => {
    env.wide = false
    const { w } = await mountShell('/bookings')
    expect(q('[data-testid="sidebar"]')).toBeNull()
    const toggle = q<HTMLButtonElement>('[data-testid="sidebar-toggle"]')!
    expect(toggle.getAttribute('aria-label')).toBe('Open menu')
    expect(toggle.getAttribute('aria-expanded')).toBe('false')
    toggle.focus()
    toggle.click()
    const sheet = await until(() => q('[data-testid="nav-drawer"]'))
    expect(sheet.getAttribute('role')).toBe('dialog')
    await until(() => document.activeElement === q('[data-testid="nav-drawer"] [data-testid="nav-bookings"]'))
    expect(toggle.getAttribute('aria-expanded')).toBe('true')
    const close = q('[data-testid="sidebar-collapse"]')!
    expect(close.getAttribute('aria-label')).toBe('Close menu')
    // Tab from the last link wraps inside the sheet, never to the page behind
    const links = [...sheet.querySelectorAll<HTMLElement>('a, button')]
    const last = links[links.length - 1]
    last.focus()
    press('Tab', last)
    await until(() => sheet.contains(document.activeElement) && document.activeElement !== last)
    press('Escape', document.activeElement!)
    await until(() => !q('[data-testid="nav-drawer"]'))
    await until(() => document.activeElement === toggle)
    w.unmount()
  })

  it('closes when a screen is picked', async () => {
    env.wide = false
    const { w, router } = await mountShell('/bookings')
    q<HTMLButtonElement>('[data-testid="sidebar-toggle"]')!.click()
    await until(() => q('[data-testid="nav-drawer"] [data-testid="nav-teams"]'))
    q<HTMLAnchorElement>('[data-testid="nav-drawer"] [data-testid="nav-teams"]')!.click()
    await until(() => router.currentRoute.value.path === '/teams')
    await until(() => !q('[data-testid="nav-drawer"]'))
    w.unmount()
  })
})

describe('shell motion', () => {
  it('no shell or common file animates a width, uses the old rail classes or an off-token duration', () => {
    const files = {
      ...import.meta.glob('../*.vue', { query: '?raw', import: 'default', eager: true }),
      ...import.meta.glob('../../common/*.vue', { query: '?raw', import: 'default', eager: true }),
    } as Record<string, string>
    expect(Object.keys(files).length).toBeGreaterThan(10)
    for (const [f, src] of Object.entries(files)) {
      expect(src, f).not.toMatch(/transition[^"'\n]*width|transition-all|transition-\[|bc-aside|bc-label|data-sidebar|duration-\d|duration-\[/)
    }
  })
})
