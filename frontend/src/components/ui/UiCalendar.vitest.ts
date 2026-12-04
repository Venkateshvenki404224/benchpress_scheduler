// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import UiCalendar from './UiCalendar.vue'

describe('UiCalendar', () => {
  it('labels days, disables unavailable ones, honours min/max and emits month change', async () => {
    const w = mount(UiCalendar, {
      attachTo: document.body,
      props: {
        month: '2026-12',
        locale: 'en-GB',
        timeZone: 'UTC',
        weekStartsOn: 1,
        minValue: '2026-12-03',
        maxValue: '2027-01-20',
        isDateUnavailable: (iso: string) => iso === '2026-12-10',
        size: 'lg',
      },
    })
    const day = (iso: string) => w.find(`[data-value="${iso}"]`)
    expect(day('2026-12-15').attributes('aria-label')).toBe('Tuesday, 15 December 2026')
    expect(day('2026-12-10').attributes('aria-label')).toContain('no times')
    expect(day('2026-12-10').attributes('aria-disabled')).toBe('true')
    expect(day('2026-12-01').attributes('aria-disabled')).toBe('true') // before minValue
    expect(day('2026-12-15').attributes('aria-disabled')).toBeUndefined()
    expect(day('2026-12-15').classes()).toContain('h-11')
    expect(day('2026-12-15').classes()).toContain('min-w-11')
    expect(w.findAll('th')[0].text().toLowerCase()).toBe('m')
    await w.find('[aria-label="Next month"]').trigger('click')
    expect(w.emitted('update:month')?.[0]).toEqual(['2027-01'])
    w.unmount()
  })

  it('emits the picked day and respects availableDays', async () => {
    const w = mount(UiCalendar, { attachTo: document.body, props: { month: '2026-12', timeZone: 'UTC', locale: 'en-GB', availableDays: ['2026-12-14'] } })
    await w.find('[data-value="2026-12-15"]').trigger('click')
    expect(w.emitted('update:modelValue')).toBeUndefined()
    await w.find('[data-value="2026-12-14"]').trigger('click')
    expect(w.emitted('update:modelValue')?.[0]).toEqual(['2026-12-14'])
    w.unmount()
  })
})
