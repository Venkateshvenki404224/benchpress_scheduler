// @vitest-environment jsdom
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const get = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: vi.fn() } }))
import TeamCounts from '../TeamCounts.vue'

const rows = (n: number) => ({ rule_text: '', rows: [{ host: 'H1', display_name: 'Demo Host One', priority: 1, weight: 100, confirmed: n }] })

describe('TeamCounts', () => {
  beforeEach(() => get.mockReset())
  it('shows counts and the rule, and refetches on Refresh and focus', async () => {
    get.mockResolvedValueOnce(rows(2)).mockResolvedValueOnce(rows(3)).mockResolvedValueOnce(rows(4))
    const w = mount(TeamCounts, { props: { team: 'T1' }, attachTo: document.body })
    await flushPromises()
    expect(w.get('[data-testid=count-H1]').text()).toContain('2')
    expect(w.get('[data-testid=team-rule]').text()).toContain('fewest bookings for their weight')
    await w.get('[data-testid=team-counts-refresh]').trigger('click')
    await flushPromises()
    expect(w.get('[data-testid=count-H1]').text()).toContain('3')
    window.dispatchEvent(new Event('focus'))
    await flushPromises()
    expect(w.get('[data-testid=count-H1]').text()).toContain('4')
    w.unmount()
  })
  it('empty and error states', async () => {
    get.mockResolvedValueOnce({ rule_text: '', rows: [] })
    let w = mount(TeamCounts, { props: { team: 'T1' } })
    await flushPromises()
    expect(w.text()).toContain('No hosts to count yet')
    get.mockRejectedValueOnce(new Error('boom'))
    w = mount(TeamCounts, { props: { team: 'T1' } })
    await flushPromises()
    expect(w.find('[role=alert]').exists()).toBe(true)
  })
})
