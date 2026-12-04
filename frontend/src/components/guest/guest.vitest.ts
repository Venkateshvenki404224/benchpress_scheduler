// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import { contrast } from '@/design/brand.js'
import GuestShell from './GuestShell.vue'
import StateScreens from './StateScreens.vue'
import { readableOn, safeColor, safeUrl } from './guestKit'

function router(embed: boolean) {
  return createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/', component: { template: '<div />' }, meta: embed ? { embed: true } : {} }],
  })
}
async function shell(embed: boolean, props: Record<string, unknown> = {}) {
  const r = router(embed)
  r.push('/')
  await r.isReady()
  return mount(GuestShell, { props, slots: { default: '<p id="c">content</p>' }, global: { plugins: [r] } })
}

afterEach(() => {
  document.head.querySelectorAll('meta[name=robots]').forEach((m) => m.remove())
  document.documentElement.classList.remove('bp-embed')
  vi.restoreAllMocks()
})

describe('state screens words', () => {
  it.each([
    ['notfound', 'Page not found'],
    ['nomonth', 'Try next month.'],
    ['outside', 'That date is not open for booking'],
    ['error', 'Retry'],
    ['offline', 'Your answers are kept.'],
  ])('%s', (kind, text) => {
    const w = mount(StateScreens, { props: { kind: kind as any, who: 'Demo Host', earliest: '8 Dec', latest: '8 Mar' } })
    expect(w.text()).toContain(text)
  })
  it('action emits', async () => {
    const w = mount(StateScreens, { props: { kind: 'error' } })
    await w.find('[data-testid=state-action]').trigger('click')
    expect(w.emitted('action')).toHaveLength(1)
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
})

describe('colour and url helpers', () => {
  it('picks text with at least 4.5:1 for many colours', () => {
    for (const hex of ['#4361EE', '#FFFF00', '#808080', '#767676', '#00A0A0', '#FF5500', '#0F6E64', '#FFFFFF', '#000000'])
      expect(contrast(readableOn(hex), hex)).toBeGreaterThanOrEqual(4.5)
  })
  it('rejects unsafe values', () => {
    expect(safeColor('red;background:url(x)')).toBe('')
    expect(safeUrl('javascript:alert(1)')).toBe('')
    expect(safeUrl('//evil.example/x')).toBe('')
    expect(safeUrl('/files/a.png')).toBe('/files/a.png')
  })
})
