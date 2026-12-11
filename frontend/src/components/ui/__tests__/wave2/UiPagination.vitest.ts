// @vitest-environment jsdom
// UiPagination (plan 40 T-13): Reka Pagination as a nav landmark; the current page has aria-current="page";
// Previous and Next are UiButtons with the screen's testids; every control is a native button (Enter and Space).
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import src from '../../UiPagination.vue?raw'
import UiPagination from '../../UiPagination.vue'
import { tick } from '../wave0a/helpers'

function mountPages(props: Record<string, unknown> = {}) {
  const w = mount(UiPagination, {
    attachTo: document.body,
    props: {
      page: 1,
      total: 95,
      itemsPerPage: 20,
      prevTestid: 'log-prev',
      nextTestid: 'log-next',
      ...props,
      'onUpdate:page': (p: number) => w.setProps({ page: p }),
    },
    attrs: { 'data-testid': 'log-pages' },
  })
  return w
}

describe('UiPagination', () => {
  it('has the Reka link and the landmark note in its header and is no longer a stub', () => {
    expect(src).toContain('https://reka-ui.com/docs/components/pagination')
    expect(src).toContain('https://www.w3.org/WAI/ARIA/apg/practices/landmark-regions/')
    expect(src).toMatch(/from 'reka-ui'/)
    expect(src).not.toContain('STUB')
  })

  it('is a nav named "Pages"; page 1 has aria-current; Previous is disabled; testids sit on the buttons', () => {
    const w = mountPages()
    const nav = w.get('[data-testid="log-pages"]')
    expect(nav.element.tagName).toBe('NAV')
    expect(nav.attributes('aria-label')).toBe('Pages')
    const current = w.findAll('[aria-current="page"]')
    expect(current.length).toBe(1)
    expect(current[0].attributes('data-page')).toBe('1')
    expect(current[0].text()).toBe('1')
    const prev = w.get('[data-testid="log-prev"]')
    const next = w.get('[data-testid="log-next"]')
    expect(prev.element.tagName).toBe('BUTTON')
    expect(prev.attributes()).toHaveProperty('disabled')
    expect(prev.text()).toContain('Previous')
    expect(next.attributes('disabled')).toBeUndefined()
    expect(next.text()).toContain('Next')
    expect(w.findAll('[data-page]').map((b) => b.text())).toEqual(['1', '2', '3', '4', '5'])
    expect(w.get('[data-part="status"]').text()).toBe('Page 1 of 5')
    w.unmount()
  })

  it('Next, a page number and Previous change the page; the last page disables Next', async () => {
    const w = mountPages()
    await w.get('[data-testid="log-next"]').trigger('click')
    await tick()
    expect(w.emitted('update:page')!.at(-1)).toEqual([2])
    expect(w.get('[aria-current="page"]').attributes('data-page')).toBe('2')
    await w.get('[data-page="5"]').trigger('click')
    await tick()
    expect(w.emitted('update:page')!.at(-1)).toEqual([5])
    expect(w.get('[data-testid="log-next"]').attributes()).toHaveProperty('disabled')
    await w.get('[data-testid="log-prev"]').trigger('click')
    await tick()
    expect(w.emitted('update:page')!.at(-1)).toEqual([4])
    expect(w.get('[data-part="status"]').text()).toBe('Page 4 of 5')
    w.unmount()
  })

  it('keyboard: every control is a native type=button in the Tab order (Enter and Space press it)', () => {
    const w = mountPages({ page: 2 })
    const controls = w.findAll('button')
    expect(controls.length).toBe(7) // Previous, 5 pages, Next
    for (const b of controls) {
      expect(b.attributes('type')).toBe('button')
      expect(b.attributes('tabindex')).not.toBe('-1')
    }
    w.unmount()
  })

  it('long lists show the edges and an ellipsis hidden from screen readers; compact shows only the words', async () => {
    const w = mountPages({ total: 400, page: 10 })
    await tick()
    const pages = w.findAll('[data-page]').map((b) => b.text())
    expect(pages[0]).toBe('1')
    expect(pages.at(-1)).toBe('20')
    expect(pages).toContain('10')
    const ellipses = w.findAll('[data-type="ellipsis"]')
    expect(ellipses.length).toBe(2)
    expect(ellipses[0].attributes('aria-hidden')).toBe('true')
    w.unmount()
    const c = mountPages({ total: 400, page: 3, compact: true })
    expect(c.findAll('[data-page]').length).toBe(0)
    expect(c.get('[data-part="status"]').text()).toBe('Page 3 of 20')
    c.unmount()
  })

  it('renders nothing with a single page', () => {
    const w = mountPages({ total: 12 })
    expect(w.find('nav').exists()).toBe(false)
  })
})
