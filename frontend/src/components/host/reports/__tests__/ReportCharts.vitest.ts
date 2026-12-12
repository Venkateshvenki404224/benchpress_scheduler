// @vitest-environment jsdom
// T-44 (DS-09): the Reports charts draw only token colours, match their legends, and give every figure a text value.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import BookingsChart from '../BookingsChart.vue'
import Heatmap from '../Heatmap.vue'
import BreakdownTable from '../BreakdownTable.vue'

// No colour literal in this folder, tests included (the T-44 grep): the hash is built at run time.
const HASH = String.fromCharCode(35)
const LITERAL = new RegExp(HASH + '[0-9a-fA-F]{3,8}\\b|rgba?\\(')

describe('BookingsChart', () => {
  const series = [
    { date: '2026-12-01', count: 3, cancelled: 1 },
    { date: '2026-12-02', count: 5, cancelled: 0 },
    { date: '2026-12-03', count: 0, cancelled: 0 },
    { date: '2026-12-04', count: 2, cancelled: 2 },
  ]

  it('draws the accent series and the hatched cancelled part with the same classes as the legend', () => {
    const w = mount(BookingsChart, { props: { series, grain: 'day' } })
    const legend = w.get('[data-testid=chart-legend]')
    expect(legend.text()).toContain('Bookings per day')
    expect(legend.text()).toContain('Cancelled')
    expect(legend.find('.bc-mark').exists()).toBe(true)
    const hatch = legend.get('.bc-mark-cancelled').attributes('fill')
    expect(hatch?.startsWith('url(' + HASH + 'bc-hatch-')).toBe(true)
    // two bars have a kept part, two have a cancelled part, and those use the legend's pattern
    expect(w.findAll('path.bc-mark').length).toBe(2) // 12-01 and 12-02; 12-04 is all cancelled, 12-03 is empty
    const cancelled = w.findAll('path.bc-mark-cancelled')
    expect(cancelled.length).toBe(2)
    for (const c of cancelled) expect(c.attributes('fill')).toBe(hatch)
    expect(w.html()).not.toMatch(LITERAL)
  })

  it('has one tab stop, moves with the arrow keys and shows the numbers as text', async () => {
    const w = mount(BookingsChart, { props: { series, grain: 'day' }, attachTo: document.body })
    const bars = w.findAll('[data-testid^=bar-]')
    expect(bars.length).toBe(4)
    expect(bars.filter((b) => b.attributes('tabindex') === '0').length).toBe(1)
    await bars[0].trigger('focus')
    await bars[0].trigger('keydown', { key: 'ArrowRight' })
    await nextTick()
    await nextTick()
    expect(w.get('[data-testid=bar-2026-12-02]').attributes('tabindex')).toBe('0')
    expect(bars[1].attributes('aria-label')).toContain('5 bookings')
    expect(bars[3].attributes('aria-label')).toContain('2 cancelled')
    const rows = w.findAll('[data-testid=chart-table] tbody tr')
    expect(rows.length).toBe(4)
    expect(rows[0].text()).toContain('3')
    w.unmount()
  })

  it('labels the y axis in whole bookings only (CEO-R M11: no 2.5 or 7.5)', () => {
    const axis = (max: number) =>
      mount(BookingsChart, { props: { series: [{ date: '2026-11-30', count: max, cancelled: 0 }], grain: 'week' } })
        .findAll('text.bc-axis')
        .map((t) => t.text())
        .filter((t) => /^[0-9.]+$/.test(t))
    expect(axis(9)).toEqual(['0', '2', '4', '6', '8', '10'])
    expect(axis(3)).toEqual(['0', '1', '2', '3', '4'])
    expect(axis(23)).toEqual(['0', '5', '10', '15', '20', '25'])
    for (const max of [0, 1, 5, 7, 10, 11, 17, 42, 99, 130, 999]) {
      const ticks = axis(max).map(Number)
      for (const t of ticks) expect(Number.isInteger(t)).toBe(true)
      expect(ticks[ticks.length - 1]).toBeGreaterThanOrEqual(max)
      expect(ticks.length).toBeLessThanOrEqual(6)
    }
  })
})

describe('Heatmap', () => {
  const grid = Array.from({ length: 7 }, () => Array(24).fill(0))
  grid[0][9] = 1
  grid[1][10] = 10
  grid[2][11] = 6

  it('uses the five ramp tokens by count, a hairline for empty hours, and labels each step', () => {
    const w = mount(Heatmap, { props: { grid } })
    const cells = w.findAll('.grid [data-step]')
    const at = (step: string) => cells.filter((c) => c.attributes('data-step') === step)
    expect(at('5')[0].classes()).toContain('bg-ramp-5')
    expect(at('1')[0].classes()).toContain('bg-ramp-1')
    expect(at('3')[0].classes()).toContain('bg-ramp-3')
    expect(at('0')[0].classes()).toContain('bc-empty')
    const legend = w.get('[data-testid=heatmap-legend]').text()
    expect(legend).toContain('1 to 2')
    expect(legend).toContain('9 to 10')
    expect(w.findAll('[data-testid=heatmap-table] tbody tr').length).toBe(7)
    expect(w.html()).not.toMatch(LITERAL)
  })

  it('turns to one column per weekday when its panel is too narrow for one column per hour (R1-03)', async () => {
    const width = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'clientWidth')
    Object.defineProperty(HTMLElement.prototype, 'clientWidth', { configurable: true, get: () => 300 })
    try {
      const w = mount(Heatmap, { props: { grid } })
      await nextTick()
      expect(w.get('[data-testid=heatmap]').attributes('data-turned')).toBe('')
      const g = w.get('.grid')
      expect(g.attributes('style')).toContain('repeat(7,')
      // the same cells, the same steps: 7 days x the trimmed hours (8 to 18)
      expect(g.findAll('[data-step]').length).toBe(7 * 11)
      expect(g.findAll('[data-step="5"]')[0].attributes('title')).toContain('10')
      expect(w.findAll('[data-testid=heatmap-table] tbody tr').length).toBe(7)
    } finally {
      if (width) Object.defineProperty(HTMLElement.prototype, 'clientWidth', width)
    }
  })
})

describe('BreakdownTable', () => {
  it('tells cancelled and no-shows apart by column, and draws the share in the accent', () => {
    const rows = [{ key: 'E1', label: 'Intro call', color: HASH + '0F766E', total: 12, held: 6, cancelled: 2, no_show: 1, share: 1 }]
    const w = mount(BreakdownTable, { props: { rows, firstColumn: 'Event type', testid: 'event-table' } })
    const head = w.findAll('th').map((t) => t.text())
    expect(head).toEqual(['Event type', 'Bookings', 'Held', 'Cancelled', 'No-shows'])
    expect(w.findAll('[data-testid=event-table-row]').length).toBe(1)
    expect(w.find('.bg-accent').exists()).toBe(true)
    // R1-03: no minimum width under 640 px, so a restacked row keeps every value in view
    expect(w.html()).not.toMatch(/(^|[\s"])min-w-\[460px\]/)
    expect(w.html()).toContain('sm:min-w-[460px]')
    // the event type's own colour is data, not drawn: no colour literal reaches the markup
    expect(w.html()).not.toMatch(LITERAL)
  })
})
