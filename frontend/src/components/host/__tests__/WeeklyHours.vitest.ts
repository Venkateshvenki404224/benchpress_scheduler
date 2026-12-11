// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import WeeklyHours from '../WeeklyHours.vue'

const base = [{ day: 'Monday', start: '09:00', end: '17:00' }]
function last(w: any) {
  const ev = w.emitted('update:modelValue')
  return ev![ev!.length - 1][0] as any[]
}
describe('WeeklyHours', () => {
  it('shows a day off as Unavailable and switching a day on adds 09:00-17:00', async () => {
    const w = mount(WeeklyHours, { props: { modelValue: base } })
    expect(w.get('[data-testid="day-Tuesday"]').text()).toContain('Unavailable')
    await w.get('[data-testid="day-switch-Tuesday"]').trigger('click')
    expect(last(w)).toContainEqual({ day: 'Tuesday', start: '09:00', end: '17:00' })
  })
  it('adds and removes a range', async () => {
    const w = mount(WeeklyHours, { props: { modelValue: base } })
    await w.get('[data-testid="day-Monday"] [data-testid="range-add"]').trigger('click')
    expect(last(w).filter((r) => r.day === 'Monday')).toHaveLength(2)
    await w.get('[data-testid="day-Monday"] [data-testid="range-remove"]').trigger('click')
    expect(last(w)).toHaveLength(0)
  })
  it('marks the day the server named', () => {
    const w = mount(WeeklyHours, { props: { modelValue: base, errorDay: 'Monday' } })
    expect(w.get('[data-testid="day-Monday"]').attributes('data-invalid')).toBeDefined()
  })

  it('says on the end time when a range ends before it starts', () => {
    const w = mount(WeeklyHours, { props: { modelValue: [{ day: 'Monday', start: '17:00', end: '09:00' }] } })
    expect(w.get('[data-testid="range-end-error"]').text()).toContain('The end time must be after the start time.')
    expect(w.get('[data-testid="range-end"]').attributes('aria-invalid')).toBe('true')
    expect(w.get('[data-testid="day-switch-Monday"]').attributes('aria-label')).toBe('Monday available')
  })
})
