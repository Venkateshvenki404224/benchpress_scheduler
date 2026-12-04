// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import UiCombobox from './UiCombobox.vue'

const zones = Array.from({ length: 420 }, (_, i) => ({ label: `Zone/City_${i}`, value: `Zone/City_${i}` }))
zones.push({ label: 'Europe/Paris', value: 'Europe/Paris' })
const tick = () => new Promise((r) => setTimeout(r, 20))

describe('UiCombobox', () => {
  it('caps the rendered rows, filters fast and picks with the keyboard', async () => {
    const w = mount(UiCombobox, { attachTo: document.body, props: { options: zones, label: 'Time zone', modelValue: null } })
    const input = w.find('input')
    expect(input.attributes('role')).toBe('combobox')
    await input.trigger('focus')
    await w.find('button').trigger('click')
    await tick()
    expect(document.body.querySelectorAll('[role="option"]').length).toBe(80)
    expect(document.body.textContent).toContain('Keep typing to narrow the list')

    const t0 = performance.now()
    await input.setValue('pari')
    await tick()
    expect(performance.now() - t0).toBeLessThan(300)
    const opts = document.body.querySelectorAll('[role="option"]')
    expect(opts.length).toBe(1)
    expect(opts[0].textContent).toContain('Europe/Paris')

    await input.trigger('keydown', { key: 'ArrowDown' })
    await input.trigger('keydown', { key: 'Enter' })
    await tick()
    expect(w.emitted('update:modelValue')?.[0]).toEqual(['Europe/Paris'])
    w.unmount()
  })

  it('shows the empty text when nothing matches', async () => {
    const w = mount(UiCombobox, { attachTo: document.body, props: { options: zones, label: 'Zone', modelValue: null } })
    await w.find('button').trigger('click')
    await w.find('input').setValue('zzzzqq')
    await nextTick()
    await tick()
    expect(document.body.textContent).toContain('No match')
    w.unmount()
  })
})
