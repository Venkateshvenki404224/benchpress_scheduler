// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import UiLink from '../../UiLink.vue'

const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<p />' } }, { name: 'b', path: '/bookings', component: { template: '<p />' } }] })

describe('UiLink', () => {
  it('renders an underlined <a href> with data-testid on it', () => {
    const a = mount(UiLink, { props: { href: '/book/x' }, attrs: { 'data-testid': 'l' }, slots: { default: 'Booking page' } }).get('[data-testid=l]')
    expect(a.element.tagName).toBe('A')
    expect(a.attributes('href')).toBe('/book/x')
    expect(a.classes()).toContain('underline')
  })

  it('to renders a RouterLink', () => {
    const a = mount(UiLink, { props: { to: { name: 'b' } }, slots: { default: 'All' }, global: { plugins: [router] } }).get('a')
    expect(a.attributes('href')).toBe('/bookings')
  })

  it('external opens a new tab safely and says so to screen readers', () => {
    const a = mount(UiLink, { props: { href: 'https://example.com', external: true }, slots: { default: 'Help' } }).get('a')
    expect(a.attributes('target')).toBe('_blank')
    expect(a.attributes('rel')).toBe('noopener noreferrer')
    expect(a.find('.visually-hidden').text()).toContain('(opens in a new tab)')
  })

  it('standalone gets a 24 px target; disabled has no href', () => {
    expect(mount(UiLink, { props: { href: '/x', standalone: true } }).get('a').classes()).toContain('min-h-6')
    const d = mount(UiLink, { props: { href: '/x', disabled: true } }).get('a')
    expect(d.attributes('href')).toBeUndefined()
    expect(d.attributes('aria-disabled')).toBe('true')
  })
})
