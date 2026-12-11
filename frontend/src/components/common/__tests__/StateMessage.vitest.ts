// @vitest-environment jsdom
// T-25 close-out: StateMessage is a thin use of UiDataState and keeps its API (state, message, error, rows, @retry;
// data-testid on the root).
import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import StateMessage from '../StateMessage.vue'

describe('StateMessage', () => {
  it('renders through UiDataState with the test id and state on the root', () => {
    const w = mount(StateMessage, { props: { state: 'empty', message: 'No one is waiting.' }, attrs: { 'data-testid': 'sm' } })
    const root = w.get('[data-testid="sm"]')
    expect(root.attributes('data-state')).toBe('empty')
    expect(root.text()).toContain('No one is waiting.')
  })

  it('loading is busy, shows nothing for 300 ms, then the given number of skeleton rows', async () => {
    vi.useFakeTimers()
    const w = mount(StateMessage, { props: { state: 'loading', rows: 5 }, attrs: { 'data-testid': 'sm' } })
    const root = w.get('[data-testid="sm"]')
    expect(root.attributes('aria-busy')).toBe('true')
    expect(w.find('[data-part="skeleton"]').exists()).toBe(false)
    vi.advanceTimersByTime(310)
    await w.vm.$nextTick()
    expect(w.find('[data-part="skeleton"]').exists()).toBe(true)
    expect(w.find('[data-part="skeleton"]').element.children.length).toBe(5)
    vi.useRealTimers()
  })

  it('error says what broke and emits retry from Try again', async () => {
    const w = mount(StateMessage, { props: { state: 'error', message: 'The list did not load.' } })
    const alert = w.get('[role="alert"]')
    expect(alert.text()).toContain('The list did not load.')
    await w.get('button').trigger('click')
    expect(w.emitted('retry')).toHaveLength(1)
  })
})
