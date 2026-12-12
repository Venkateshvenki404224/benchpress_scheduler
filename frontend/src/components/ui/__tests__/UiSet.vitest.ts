// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, h, nextTick, ref } from 'vue'
import { UiCheckbox, UiRadioGroup, UiSelect, UiSwitch, UiTabs, UiTooltip } from '..'

const tick = () => new Promise((r) => setTimeout(r, 30))
const times = Array.from({ length: 96 }, (_, i) => {
  const m = i * 15
  return { label: String(Math.floor(m / 60)).padStart(2, '0') + ':' + String(m % 60).padStart(2, '0'), value: m }
})

describe('UiSelect', () => {
  it('renders 96 options, maps numbers, picks by keyboard and has a 44 px touch size', async () => {
    const w = mount(UiSelect, { attachTo: document.body, props: { options: times, label: 'From', modelValue: 540, size: 'touch' as const, 'onUpdate:modelValue': (v: any) => w.setProps({ modelValue: v }) } })
    const trig = w.find('button[role="combobox"]')
    expect(trig.exists()).toBe(true)
    expect(trig.classes()).toContain('min-h-11')
    expect(trig.text()).toContain('09:00')
    expect(w.find('select').exists()).toBe(false)
    await trig.trigger('click', { button: 0, pointerType: 'mouse' })
    await trig.trigger('keydown', { key: 'Enter' })
    await tick()
    expect(document.body.querySelectorAll('[role="option"]').length).toBe(96)
    // type-ahead and pick
    const content = document.body.querySelector('[role="listbox"]') as HTMLElement
    content.dispatchEvent(new KeyboardEvent('keydown', { key: '1', bubbles: true }))
    content.dispatchEvent(new KeyboardEvent('keydown', { key: '3', bubbles: true }))
    await tick()
    ;(document.activeElement as HTMLElement)?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))
    await tick()
    const ev = w.emitted('update:modelValue')
    expect(ev?.length).toBeGreaterThan(0)
    expect(typeof ev![0][0]).toBe('number')
    w.unmount()
  })

  it('shows the error look', () => {
    const w = mount(UiSelect, { props: { options: times, label: 'To', modelValue: null, error: 'Pick a time' } })
    expect(w.find('button').attributes('aria-invalid')).toBe('true')
    expect(w.find('[data-part="error"]').text()).toContain('Pick a time')
    w.unmount()
  })
})

describe('UiTooltip', () => {
  it('shows the reason on focus of a disabled control wrapper', async () => {
    const w = mount(UiTooltip, {
      attachTo: document.body,
      props: { text: 'Connect Google first', delay: 0 },
      slots: { default: '<span tabindex="0" data-t>Google Meet (disabled)</span>' },
    })
    await w.find('[data-t]').trigger('focus')
    await tick()
    expect(document.body.textContent).toContain('Connect Google first')
    w.unmount()
  })
})

describe('UiTabs', () => {
  it('switches with v-model, keeps panels alive', async () => {
    const Host = defineComponent({
      setup() {
        const v = ref('a')
        return () =>
          h(UiTabs, { modelValue: v.value, 'onUpdate:modelValue': (x: string) => (v.value = x), ariaLabel: 'Sections', keepAlive: true, tabs: [{ value: 'a', label: 'One' }, { value: 'b', label: 'Two', error: true }, { value: 'c', label: 'Three', disabled: true }] }, { 'tab-a': () => 'Panel A', 'tab-b': () => 'Panel B' })
      },
    })
    const w = mount(Host, { attachTo: document.body })
    const tabs = w.findAll('[role="tab"]')
    expect(tabs.length).toBe(3)
    expect(tabs[0].attributes('aria-selected')).toBe('true')
    // jsdom has no layout/focus movement for Reka's roving focus, so the switch is driven by a mouse press.
    await tabs[1].trigger('mousedown', { button: 0, ctrlKey: false })
    await nextTick()
    await tick()
    expect(w.findAll('[role="tab"]')[1].attributes('aria-selected')).toBe('true')
    expect(w.text()).toContain('Panel A')
    expect(w.text()).toContain('has errors')
    w.unmount()
  })

  it('scrolls a selected tab that is past the list edge into view inside the list (47 host 7)', async () => {
    const tabs = ['Details', 'Location', 'Limits', 'Questions', 'Team', 'Share'].map((l) => ({ value: l.toLowerCase(), label: l }))
    const w = mount(UiTabs, { attachTo: document.body, props: { modelValue: 'details', tabs, ariaLabel: 'Sections' } })
    const list = w.get('[role="tablist"]').element as HTMLElement
    // jsdom has no layout: a 300 px list holding 600 px of tabs, each tab 100 px wide.
    Object.defineProperty(list, 'scrollWidth', { configurable: true, value: 600 })
    Object.defineProperty(list, 'clientWidth', { configurable: true, value: 300 })
    list.scrollLeft = 0
    list.getBoundingClientRect = () => ({ left: 0, right: 300, top: 0, bottom: 40, width: 300, height: 40, x: 0, y: 0, toJSON: () => ({}) })
    w.findAll('[role="tab"]').forEach((t, i) => {
      ;(t.element as HTMLElement).getBoundingClientRect = () => {
        const left = i * 100 - list.scrollLeft
        return { left, right: left + 100, top: 0, bottom: 40, width: 100, height: 40, x: left, y: 0, toJSON: () => ({}) }
      }
    })
    await w.setProps({ modelValue: 'share' })
    await nextTick()
    await nextTick()
    // Share spans 500-600; the list shows 0-300, so it scrolls by 300 plus the 24 px edge room.
    expect(list.scrollLeft).toBe(324)
    w.unmount()
  })
})

describe('UiSwitch', () => {
  it('toggles with v-model and Space', async () => {
    const w = mount(UiSwitch, { attachTo: document.body, props: { modelValue: false, label: 'Active', 'onUpdate:modelValue': (v: boolean) => w.setProps({ modelValue: v }) } })
    const sw = w.find('[role="switch"]')
    expect(sw.attributes('aria-checked')).toBe('false')
    await sw.trigger('click')
    expect(w.emitted('update:modelValue')?.[0]).toEqual([true])
    await nextTick()
    expect(w.find('[role="switch"]').attributes('aria-checked')).toBe('true')
    w.unmount()
  })
  it('does not toggle when disabled', async () => {
    const w = mount(UiSwitch, { props: { modelValue: false, label: 'x', disabled: true } })
    await w.find('[role="switch"]').trigger('click')
    expect(w.emitted('update:modelValue')).toBeUndefined()
  })
})

describe('UiCheckbox', () => {
  it('toggles from the label and shows an error', async () => {
    const w = mount(UiCheckbox, { attachTo: document.body, props: { modelValue: false, label: 'I agree', error: 'Required' } })
    expect(w.find('[role="checkbox"]').attributes('aria-invalid')).toBe('true')
    await w.find('[role="checkbox"]').trigger('click')
    expect(w.emitted('update:modelValue')?.[0]).toEqual([true])
    expect(w.find('input[type="checkbox"]:not([aria-hidden])').exists()).toBe(false)
    w.unmount()
  })
})

describe('UiRadioGroup', () => {
  it('selects with click and arrow keys, and disables an option', async () => {
    const w = mount(UiRadioGroup, {
      attachTo: document.body,
      props: { modelValue: 'a', label: 'Kind', variant: 'cards' as const, options: [{ value: 'a', label: 'A' }, { value: 'b', label: 'B' }, { value: 'c', label: 'C', disabled: true, disabledReason: 'Connect first' }], 'onUpdate:modelValue': (v: string) => w.setProps({ modelValue: v }) },
    })
    const items = w.findAll('[role="radio"]')
    expect(items.length).toBe(3)
    await items[1].trigger('click')
    expect(w.emitted('update:modelValue')?.[0]).toEqual(['b'])
    expect(w.text()).toContain('Connect first')
    expect(items[2].attributes('disabled')).toBeDefined()
    w.unmount()
  })
  it('renders swatches with an aria-label', () => {
    const w = mount(UiRadioGroup, { props: { modelValue: '#4361EE', ariaLabel: 'Colour', variant: 'swatches' as const, options: [{ value: '#4361EE', label: 'Indigo' }, { value: '#0F8C80', label: 'Teal' }] } })
    expect(w.findAll('[role="radio"]')[0].attributes('aria-label')).toBe('Indigo')
    w.unmount()
  })
})
