// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import DateOverrides from '../DateOverrides.vue'

const rows = [
  { date: '2026-12-25', is_unavailable: 1 },
  { date: '2026-12-31', date_to: '2027-01-02', is_unavailable: 0, start: '10:00', end: '12:00' },
]
function last(w: any) {
  const ev = w.emitted('update:modelValue')
  return ev![ev!.length - 1][0] as any[]
}
describe('DateOverrides', () => {
  it('shows the empty note and the rows', () => {
    expect(mount(DateOverrides, { props: { modelValue: [] } }).find('[data-testid="no-overrides"]').exists()).toBe(true)
    const w = mount(DateOverrides, { props: { modelValue: rows } })
    expect(w.findAll('[data-testid="override-row"]')).toHaveLength(2)
    expect(w.findAll('[data-testid="override-start"]')).toHaveLength(1)
  })
  it('removes a row and reopens a closed one with hours', async () => {
    const w = mount(DateOverrides, { props: { modelValue: rows } })
    await w.findAll('[data-testid="override-remove"]')[0].trigger('click')
    expect(last(w)).toEqual([rows[1]])
  })
  it('shows the server error text', () => {
    const w = mount(DateOverrides, { props: { modelValue: rows, errorText: '2026-12-31: the times in rows 1 and 2 overlap.' } })
    expect(w.get('[data-testid="override-error"]').text()).toContain('overlap')
  })
})
