// @vitest-environment jsdom
// 0.2.1: the switch on an event type card says what it is now: On when the type can be booked, Off when not.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import EventTypeCard, { type EventTypeRowData } from '../EventTypeCard.vue'

const row = (is_active: number): EventTypeRowData => ({
  name: 'ET-1',
  title: 'Sales demo (30 min)',
  slug: 'sales-demo',
  route_key: 'demo-host2',
  url: '/book/h/demo-host2/sales-demo',
  kind: 'One-on-one',
  duration_minutes: 30,
  color: '#E2751A',
  is_active,
  owner_label: '',
})
const show = (is_active: number) =>
  mount(EventTypeCard, { props: { row: row(is_active) }, global: { stubs: { RouterLink: { template: '<a><slot /></a>' }, UiMenu: true } } })
const switchLabel = (w: ReturnType<typeof show>) => w.get('label').text()

describe('Event type card switch', () => {
  it('reads On for a type that is on', () => {
    const w = show(1)
    expect(switchLabel(w)).toBe('On')
    expect(w.get('[role=switch]').attributes('aria-checked')).toBe('true')
    expect(w.find('[data-testid=off-badge]').exists()).toBe(false)
  })

  it('reads Off for a type that is off', () => {
    const w = show(0)
    expect(switchLabel(w)).toBe('Off')
    expect(w.get('[role=switch]').attributes('aria-checked')).toBe('false')
    expect(w.find('[data-testid=off-badge]').exists()).toBe(true)
  })

  it('follows the type when it is switched', async () => {
    const w = show(1)
    await w.setProps({ row: row(0) })
    expect(switchLabel(w)).toBe('Off')
    await w.setProps({ row: row(1) })
    expect(switchLabel(w)).toBe('On')
  })
})
