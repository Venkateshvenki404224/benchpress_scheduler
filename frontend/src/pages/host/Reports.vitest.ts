// @vitest-environment jsdom
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: vi.fn() } }))
vi.mock('vue-router', async (orig) => ({ ...((await orig()) as object), useRoute: () => ({ query: {} }) }))
import Reports from './Reports.vue'

const kpi = (value: number, previous: number) => ({ value, previous })
const report = (total = 12) => ({
  scope: 'admin',
  period: { preset: 'this_month', from: '2026-12-01', to: '2026-12-04', days: 4, previous_from: '2026-11-27', previous_to: '2026-11-30', zone: 'Asia/Kolkata' },
  kpis: {
    total: kpi(total, 8),
    held: kpi(6, 6),
    cancelled: kpi(2, 1),
    no_show: kpi(1, 0),
    pending: kpi(1, 0),
    declined: kpi(0, 0),
    cancel_rate: kpi(0.1667, 0.125),
    no_show_rate: kpi(0.1429, 0),
  },
  grain: 'day',
  series: [
    { date: '2026-12-01', count: 3, cancelled: 1 },
    { date: '2026-12-02', count: 5, cancelled: 0 },
    { date: '2026-12-03', count: 0, cancelled: 0 },
    { date: '2026-12-04', count: 4, cancelled: 1 },
  ],
  by_event_type: [{ event_type: 'E1', title: 'Intro call', color: '#0F766E', total: 12, held: 6, cancelled: 2, no_show: 1, share: 1 }],
  by_host: [{ host: 'H1', display_name: 'Demo Host One', total: 12, held: 6, cancelled: 2, no_show: 1, share: 1 }],
  heatmap: Array.from({ length: 7 }, (_, d) => Array.from({ length: 24 }, (_, h) => (d === 1 && h === 10 ? 4 : 0))),
  export_limit: 10000,
})
const filters = { scope: 'admin', event_types: [{ value: 'E1', label: 'Intro call' }], teams: [], hosts: [{ value: 'H1', label: 'Demo Host One' }] }
const route = (r: any) => (url: string) => (url === 'reports.get_report' ? r() : Promise.resolve(filters))

describe('Reports page', () => {
  beforeEach(() => get.mockReset())

  it('shows tiles with deltas, the chart and both tables', async () => {
    get.mockImplementation((url: string) => route(() => Promise.resolve(report()))(url))
    const w = mount(Reports, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(w.get('[data-testid=kpi-total] [data-testid=kpi-value]').text()).toBe('12')
    expect(w.get('[data-testid=kpi-total] [data-testid=kpi-delta]').text()).toContain('Up 50%')
    expect(w.get('[data-testid=kpi-cancelled]').text()).toContain('17%')
    expect(w.get('[data-testid=kpi-no-show]').text()).toContain('14%')
    expect(w.get('[data-testid=kpi-total] [data-testid=kpi-pending]').text()).toBe('1 pending')
    expect(w.findAll('[data-testid^=bar-]').length).toBe(4)
    expect(w.findAll('[data-testid=event-table-row]').length).toBe(1)
    expect(w.findAll('[data-testid=host-table-row]').length).toBe(1)
    // the first call carried the default period, the second the filter options
    expect(get).toHaveBeenCalledWith('reports.get_report', expect.objectContaining({ period: 'this_month', date_from: '' }))
    expect(w.text()).toContain('Asia/Kolkata')
    // hovering a bar shows its tooltip
    await w.get('[data-testid=bar-2026-12-02]').trigger('mouseenter')
    expect(w.get('[data-testid=chart-tooltip]').text()).toContain('5')
  })

  it('shows the empty state when there are no bookings', async () => {
    get.mockImplementation((url: string) => route(() => Promise.resolve({ ...report(0), by_event_type: [], by_host: [] }))(url))
    const w = mount(Reports, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(w.get('[data-testid=report-empty]').text()).toContain('No bookings in this period')
    expect(w.find('[data-testid=chart-panel]').exists()).toBe(false)
    expect(w.get('[data-testid=export-csv]').attributes('disabled')).toBeDefined()
  })

  it('shows an error with Try again', async () => {
    let n = 0
    get.mockImplementation((url: string) => route(() => (n++ ? Promise.resolve(report()) : Promise.reject(new Error('boom'))))(url))
    const w = mount(Reports, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(w.find('[data-testid=report-error]').exists()).toBe(true)
    await w.get('[data-testid=report-error] button').trigger('click')
    await flushPromises()
    expect(w.find('[data-testid=report]').exists()).toBe(true)
  })

  it('hides the by-host table for a plain host', async () => {
    get.mockImplementation((url: string) => route(() => Promise.resolve({ ...report(), scope: 'host', by_host: [] }))(url))
    const w = mount(Reports, { global: { stubs: { RouterLink: true } } })
    await flushPromises()
    expect(w.find('[data-testid=by-host]').exists()).toBe(false)
  })
})
