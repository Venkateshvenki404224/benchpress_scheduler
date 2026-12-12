// @vitest-environment jsdom
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'

const get = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: vi.fn() } }))
import TeamCounts from '../TeamCounts.vue'
import { session } from '@/stores/session'

const rows = (n: number) => ({ rule_text: '', rows: [{ host: 'H1', display_name: 'Demo Host One', confirmed: n }] })

describe('TeamCounts', () => {
  beforeEach(() => get.mockReset())
  it('shows counts and the rule, and refetches on Refresh and focus', async () => {
    get.mockResolvedValueOnce(rows(2)).mockResolvedValueOnce(rows(3)).mockResolvedValueOnce(rows(4))
    const w = mount(TeamCounts, { props: { team: 'T1' }, attachTo: document.body })
    await flushPromises()
    expect(w.get('[data-testid=count-H1]').text()).toContain('2')
    expect(w.get('[data-testid=team-counts]').text()).toContain('Bookings, last 30 days')
    expect(w.text()).not.toContain('Round robin counts')
    expect(w.get('[data-testid=team-rule]').text()).toContain(
      'For reference only. Each round robin event type picks its host by its own method and the assignment rules.',
    )
    expect(w.text()).not.toMatch(/undefined|NaN|Priority|Weight/)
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
    w.unmount()
    get.mockRejectedValueOnce(new Error('boom'))
    w = mount(TeamCounts, { props: { team: 'T1' } })
    await flushPromises()
    expect(w.find('[role=alert]').exists()).toBe(true)
    w.unmount()
  })

  it('keeps the name and the count on the first line of a restacked row', async () => {
    get.mockResolvedValueOnce(rows(5))
    const w = mount(TeamCounts, { props: { team: 'T1' } })
    await flushPromises()
    const cells = w.get('[data-testid=count-H1]').findAll('td')
    // UiTable restacks below 640 px: the naming column and the action column (Bookings) share row 1
    expect(cells[0].classes()).toContain('max-sm:row-start-1')
    expect(cells[1].classes()).toContain('max-sm:row-start-1')
    expect(cells[1].text()).toContain('5 bookings')
    w.unmount()
  })

  it('the line under the table: an admin gets the Assignment rules link, a host reads who sets them up', async () => {
    const was = session.isAdmin
    try {
      session.isAdmin = true
      get.mockResolvedValueOnce(rows(1))
      const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div />' } }] })
      let w = mount(TeamCounts, { props: { team: 'T1' }, global: { plugins: [router] } })
      await flushPromises()
      const link = w.get('[data-testid=team-rules-link]')
      expect(link.text()).toBe('Assignment rules')
      expect(link.attributes('href')).toContain('settings=assignment-rules')
      expect(w.get('[data-testid=team-rule]').text()).not.toContain('sets the rules up')
      w.unmount()
      session.isAdmin = false
      get.mockResolvedValueOnce(rows(1))
      w = mount(TeamCounts, { props: { team: 'T1' } })
      await flushPromises()
      expect(w.find('[data-testid=team-rules-link]').exists()).toBe(false)
      expect(w.get('[data-testid=team-rule]').text()).toContain('A Scheduler admin in your workspace sets the rules up.')
      w.unmount()
    } finally {
      session.isAdmin = was
    }
  })
})
