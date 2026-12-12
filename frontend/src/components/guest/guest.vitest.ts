// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import { createRouter, createMemoryHistory } from 'vue-router'
import GuestShell from './GuestShell.vue'
import StateScreens from './StateScreens.vue'
import { kindLabel, safeColor, safeUrl } from './guestKit'

// The embed height goes out through postToParent (origin rules are tested in lib/parent.vitest.ts).
vi.mock('@/lib/parent', () => ({ postToParent: vi.fn(() => true) }))

function router(embed: boolean) {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', component: { template: '<div />' }, meta: embed ? { embed: true } : {} },
      { path: '/:host', component: { template: '<div />' } },
    ],
  })
}
async function shell(embed: boolean, props: Record<string, unknown> = {}) {
  const r = router(embed)
  r.push('/')
  await r.isReady()
  return mount(GuestShell, { props, slots: { default: '<p id="c">content</p>' }, global: { plugins: [r] } })
}
async function state(props: Record<string, unknown>) {
  const r = router(false)
  r.push('/')
  await r.isReady()
  return mount(StateScreens, { props: props as any, global: { plugins: [r] } })
}

afterEach(() => {
  document.head.querySelectorAll('meta[name=robots]').forEach((m) => m.remove())
  document.documentElement.classList.remove('bp-embed')
  vi.restoreAllMocks()
  vi.useRealTimers()
})

describe('state screens words', () => {
  // T-30: words from 44-ux-spec.md §4.2 (edited expectations: 'Try next month.' -> 'Try the next month.',
  // error 'Retry' -> 'Try again', offline 'Your answers are kept.' -> the full-page offline line).
  it.each([
    ['notfound', 'Page not found'],
    ['nomonth', 'Try the next month.'],
    ['outside', 'That date is not open for booking'],
    ['error', 'Try again'],
    ['offline', 'It loads by itself when you are back online.'],
    ['expired', 'This link no longer works'],
    ['emailcap', 'Back to times'],
  ])('%s', async (kind, text) => {
    const w = await state({ kind, who: 'Demo Host', earliest: '8 Dec', latest: '8 Mar' })
    expect(w.text()).toContain(text)
  })
  it('action emits', async () => {
    const w = await state({ kind: 'error' })
    await w.find('[data-testid=state-action]').trigger('click')
    expect(w.emitted('action')).toHaveLength(1)
  })

  const KINDS = ['notfound', 'expired', 'empty', 'nomonth', 'outside', 'toosoon', 'error', 'offline', 'ratelimited', 'slottaken', 'emailcap']
  it.each(KINDS)('%s says what happened and what to do, with at most one action and none of the banned words', async (kind) => {
    const w = await state({ kind, name: 'Demo Host', who: 'Demo Host', earliest: '8 Dec', latest: '8 Mar', notice: '2 hours', month: 'January 2027' })
    expect(w.get('[data-testid=state-title]').text().length).toBeGreaterThan(3)
    expect(w.get('[data-testid=state-body]').text().length).toBeGreaterThan(10)
    expect(w.findAll('button, a').length).toBeLessThanOrEqual(1)
    expect(w.text()).not.toMatch(/please|sorry|oops|invalid|went wrong|[–—]/i)
  })
  it('the month is named when given', async () => {
    const w = await state({ kind: 'nomonth', month: 'January 2027' })
    expect(w.get('[data-testid=state-title]').text()).toBe('No times in January 2027')
  })
  it('a whole-page state is the h1; an inline one is an h2', async () => {
    expect((await state({ kind: 'notfound', page: true })).find('h1').exists()).toBe(true)
    expect((await state({ kind: 'slottaken' })).find('h2').exists()).toBe(true)
  })
  it('not found gets one link action only when there is somewhere to go', async () => {
    expect((await state({ kind: 'notfound' })).find('[data-testid=state-action]').exists()).toBe(false)
    const w = await state({ kind: 'notfound', actionTo: '/demo-host1' })
    const a = w.get('[data-testid=state-action]')
    expect(a.element.tagName).toBe('A')
    expect(a.attributes('href')).toBe('/demo-host1')
    expect(a.text()).toBe('See other meeting types')
  })
  it('the action is a 44 px UiButton (size touch)', async () => {
    const b = (await state({ kind: 'error' })).get('[data-testid=state-action]')
    expect(b.classes()).toContain('min-h-11')
    expect(b.attributes('data-variant')).toBe('primary')
  })
  it('rate limited counts down before the button can be used', async () => {
    vi.useFakeTimers()
    const w = await state({ kind: 'ratelimited' })
    const b = () => w.get('[data-testid=state-action]')
    expect(b().attributes('disabled')).toBeDefined()
    expect(b().text()).toBe('Try again (60 s)')
    vi.advanceTimersByTime(60_000)
    await nextTick()
    expect(b().attributes('disabled')).toBeUndefined()
    expect(b().text()).toBe('Try again')
  })
  it('loading shows nothing for the first second, then the skeleton', async () => {
    vi.useFakeTimers()
    const w = await state({ kind: 'loading' })
    expect(w.get('[data-testid=state-loading]').attributes('aria-busy')).toBe('true')
    expect(w.find('[aria-hidden=true]').exists()).toBe(false)
    vi.advanceTimersByTime(999)
    await nextTick()
    expect(w.find('[aria-hidden=true]').exists()).toBe(false)
    vi.advanceTimersByTime(2)
    await nextTick()
    expect(w.find('[aria-hidden=true]').exists()).toBe(true)
  })
})

describe('shell', () => {
  it('shows the powered-by footer only when boot.show_powered_by is true', async () => {
    const w = await shell(false)
    expect(w.text()).not.toContain('Powered by Benchpress Scheduler')
    const { boot } = await import('@/boot')
    boot.show_powered_by = true
    const w2 = await shell(false)
    expect(w2.text()).toContain('Powered by Benchpress Scheduler')
    boot.show_powered_by = false
  })
  it('embed has no header and noindex', async () => {
    const w = await shell(true)
    expect(w.find('[data-testid=guest-header]').exists()).toBe(false)
    expect(document.head.querySelector('meta[name=robots][content=noindex]')).not.toBeNull()
  })
  it('normal page has no noindex unless asked', async () => {
    const w = await shell(false)
    expect(document.head.querySelector('meta[name=robots]')).toBeNull()
    w.unmount()
    await shell(false, { noindex: true })
    expect(document.head.querySelector('meta[name=robots][content=noindex]')).not.toBeNull()
  })
  it('the header shows the organisation name when there is no logo, and no tenant-colour fill', async () => {
    const w = await shell(false)
    const h = w.get('[data-testid=guest-header]')
    expect(h.text()).toContain('Benchpress Scheduler')
    expect(h.html()).not.toMatch(/bg-accent|bg-primary/)
  })
  it('R1-02: the invitee can switch the theme from the header; an embed has no switch', async () => {
    const { theme, setTheme } = await import('@/stores/branding')
    setTheme('dark')
    const w = await shell(false)
    const t = w.get('[data-testid=guest-theme-toggle]')
    expect(t.attributes('aria-label')).toBe('Switch to light')
    await t.trigger('click')
    expect(theme.dark).toBe(false)
    expect(w.get('[data-testid=guest-theme-toggle]').attributes('aria-label')).toBe('Switch to dark')
    setTheme('dark')
    const e = await shell(true)
    expect(e.find('[data-testid=guest-theme-toggle]').exists()).toBe(false)
  })
  it('<html lang> and dir follow boot.lang', async () => {
    const { boot } = await import('@/boot')
    const before = boot.lang
    boot.lang = 'ar'
    await shell(false)
    expect(document.documentElement.lang).toBe('ar')
    expect(document.documentElement.dir).toBe('rtl')
    boot.lang = before
    await shell(false)
    expect(document.documentElement.lang).toBe(before || 'en')
    expect(document.documentElement.dir).toBe('ltr')
  })
})

describe('embed height (31 section 2.5.5): max(root bottom, lowest open popup bottom)', () => {
  it("posts the unchanged 'benchpress:resize' message and grows while a popup is open", async () => {
    const { postToParent } = await import('@/lib/parent')
    const { registerPopup } = await import('@/components/ui/popups')
    const sent = postToParent as unknown as ReturnType<typeof vi.fn>
    const parent = Object.getOwnPropertyDescriptor(window, 'parent')
    Object.defineProperty(window, 'parent', { configurable: true, value: {} })
    try {
      const rect = (bottom: number) => ({ bottom, top: 0, left: 0, right: 0, width: 0, height: bottom, x: 0, y: 0, toJSON() {} }) as DOMRect
      const spy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
        if (this.dataset.testid === 'guest-shell') return rect(300)
        if (this.id === 'pop') return rect(820.4)
        return rect(0)
      })
      sent.mockClear()
      const w = await shell(true)
      expect(sent).toHaveBeenLastCalledWith({ type: 'benchpress:resize', height: 300 })
      const pop = document.createElement('div')
      pop.id = 'pop'
      document.body.appendChild(pop) // in an embed UiProvider teleports it into the root; any connected element counts
      const off = registerPopup(pop)
      await nextTick()
      await nextTick()
      expect(sent).toHaveBeenLastCalledWith({ type: 'benchpress:resize', height: 821 })
      off()
      await nextTick()
      await nextTick()
      expect(sent).toHaveBeenLastCalledWith({ type: 'benchpress:resize', height: 300 })
      pop.remove()
      w.unmount()
      spy.mockRestore()
    } finally {
      if (parent) Object.defineProperty(window, 'parent', parent)
    }
  })
  it('a page that is not embedded posts nothing', async () => {
    const { postToParent } = await import('@/lib/parent')
    const sent = postToParent as unknown as ReturnType<typeof vi.fn>
    sent.mockClear()
    await shell(false)
    expect(sent).not.toHaveBeenCalled()
  })
})

describe('colour and url helpers', () => {
  it('rejects unsafe values', () => {
    expect(safeColor('red;background:url(x)')).toBe('')
    expect(safeUrl('javascript:alert(1)')).toBe('')
    expect(safeUrl('//evil.example/x')).toBe('')
    expect(safeUrl('/files/a.png')).toBe('/files/a.png')
  })
  it('kind words: nothing for one-on-one', () => {
    expect(kindLabel('One-on-one')).toBe('')
    expect(kindLabel(undefined)).toBe('')
    expect(kindLabel('Group')).toBe('Group')
    expect(kindLabel('Round robin')).toBe('With one of the team')
    expect(kindLabel('Collective')).toBe('With the whole team')
  })
})

describe('zone picker', () => {
  it('Escape closes the search even before the list has loaded', async () => {
    const { default: ZonePicker } = await import('./ZonePicker.vue')
    const w = mount(ZonePicker, { props: { tz: 'Europe/Paris', hour12: false }, attachTo: document.body })
    await w.get('[data-testid=zone-change]').trigger('click')
    await w.vm.$nextTick()
    await w.vm.$nextTick()
    // The row itself has the focus at once: the key is not lost while the searchable list is fetched.
    const row = document.activeElement as HTMLElement
    expect(row.getAttribute('tabindex')).toBe('-1')
    expect(w.find('[data-testid=zone-line]').exists()).toBe(false)
    row.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await w.vm.$nextTick()
    expect(w.get('[data-testid=zone-line]').text()).toContain('Paris')
    expect(w.emitted('update:tz')).toBeUndefined()
    w.unmount()
  })

  it('keys pressed before the list is on screen reach the search box', async () => {
    const { default: ZonePicker } = await import('./ZonePicker.vue')
    const w = mount(ZonePicker, { props: { tz: 'Europe/Paris', hour12: false }, attachTo: document.body })
    await w.get('[data-testid=zone-change]').trigger('click')
    await w.vm.$nextTick()
    await w.vm.$nextTick()
    const row = document.activeElement as HTMLElement
    for (const key of ['K', 'o', 'x', 'Backspace', 'l']) row.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }))
    await vi.waitFor(() => expect(w.find('input').exists()).toBe(true), { timeout: 3000 })
    await vi.waitFor(() => expect((w.find('input').element as HTMLInputElement).value).toBe('Kol'), { timeout: 3000 })
    expect(document.activeElement).toBe(w.find('input').element)
    w.unmount()
  })
})
