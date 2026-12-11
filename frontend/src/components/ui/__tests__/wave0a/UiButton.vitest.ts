// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import UiButton, { buttonVariant, LEGACY_VARIANTS } from '../../UiButton.vue'

const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<p />' } }, { name: 'x', path: '/x', component: { template: '<p />' } }] })

afterEach(() => vi.restoreAllMocks())

describe('UiButton', () => {
  it('keeps the old props: label, type, disabled, icon, iconRight, kbd', () => {
    const w = mount(UiButton, { props: { label: 'Save', type: 'submit', icon: 'lucide-plus', iconRight: 'lucide-arrow-right', kbd: 'Ctrl+S' } })
    const b = w.get('button')
    expect(b.attributes('type')).toBe('submit')
    expect(b.text()).toContain('Save')
    expect(b.find('.lucide-plus').attributes('aria-hidden')).toBe('true')
    expect(b.find('.lucide-arrow-right').exists()).toBe(true)
    expect(b.get('kbd').text()).toBe('Ctrl+S')
    expect(b.classes()).toContain('whitespace-nowrap')
    expect(mount(UiButton, { props: { label: 'x', disabled: true } }).get('button').attributes()).toHaveProperty('disabled')
  })

  it('loading: disabled, aria-busy, spinner and loadingText', () => {
    const b = mount(UiButton, { props: { label: 'Save', loading: true, loadingText: 'Saving' } }).get('button')
    expect(b.attributes()).toHaveProperty('disabled')
    expect(b.attributes('aria-busy')).toBe('true')
    expect(b.find('.lucide-loader-circle').exists()).toBe(true)
    expect(b.text()).toBe('Saving')
  })

  it('passes data-testid, aria-label and click to the focusable element', async () => {
    const onClick = vi.fn()
    const w = mount(UiButton, { props: { icon: 'lucide-x' }, attrs: { 'data-testid': 'close', 'aria-label': 'Close', onClick } })
    const b = w.get('[data-testid=close]')
    expect(b.element.tagName).toBe('BUTTON')
    expect(b.attributes('aria-label')).toBe('Close')
    expect(b.classes()).toContain('min-w-9') // icon only: square
    await b.trigger('click')
    expect(onClick).toHaveBeenCalledOnce()
  })

  it('sizes: sm 32, md 36 (default), lg 40, touch 44 px with 16 px text; coarse pointers get 44 px', () => {
    const cls = (size?: string) => mount(UiButton, { props: { label: 'x', size: size as never } }).get('button').classes()
    expect(cls('sm')).toContain('min-h-8')
    expect(cls()).toContain('min-h-9')
    expect(cls('lg')).toContain('min-h-10')
    expect(cls('touch')).toEqual(expect.arrayContaining(['min-h-11', 'text-md']))
    expect(cls()).toContain('[@media(pointer:coarse)]:min-h-11')
  })

  it('href renders <a href>; to renders a RouterLink; disabled links have no href', async () => {
    const a = mount(UiButton, { props: { href: '/book/x', label: 'Open' } }).get('a')
    expect(a.attributes('href')).toBe('/book/x')
    expect(a.attributes('type')).toBeUndefined()
    const r = mount(UiButton, { props: { to: { name: 'x' }, label: 'Go' }, global: { plugins: [router] } }).get('a')
    expect(r.attributes('href')).toBe('/x')
    const d = mount(UiButton, { props: { href: '/book/x', label: 'Open', disabled: true } }).get('a')
    expect(d.attributes('href')).toBeUndefined()
    expect(d.attributes('aria-disabled')).toBe('true')
  })

  it('as and asChild', () => {
    expect(mount(UiButton, { props: { as: 'span', label: 'x' } }).element.tagName).toBe('SPAN')
    const w = mount(UiButton, { props: { asChild: true, variant: 'primary' }, attrs: { 'data-testid': 'c' }, slots: { default: '<a href="/y">Y</a>' } })
    const a = w.get('[data-testid=c]')
    expect(a.element.tagName).toBe('A')
    expect(a.classes()).toContain('bg-accent')
  })

  it('maps legacy variants with one dev warning each', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    expect(buttonVariant('solid')).toBe('primary')
    expect(buttonVariant('success')).toBe('primary')
    expect(buttonVariant('outline')).toBe('secondary')
    expect(buttonVariant('subtle')).toBe('secondary')
    expect(buttonVariant('outline-primary')).toBe('secondary')
    expect(buttonVariant('outline-danger')).toBe('danger')
    expect(buttonVariant('ghost')).toBe('quiet')
    expect(buttonVariant('primary')).toBe('primary')
    expect(buttonVariant(undefined)).toBe('secondary')
    expect(warn.mock.calls.map((c) => String(c[0]))).toEqual(expect.arrayContaining([expect.stringContaining('"outline"')]))
    const before = warn.mock.calls.length
    buttonVariant('outline')
    expect(warn.mock.calls.length).toBe(before) // once per name
    expect(Object.keys(LEGACY_VARIANTS)).toEqual(expect.arrayContaining(['solid', 'outline', 'subtle', 'outline-primary', 'outline-danger', 'success']))
    const b = mount(UiButton, { props: { label: 'x', variant: 'outline-danger' } }).get('button')
    expect(b.attributes('data-variant')).toBe('danger')
  })
})
