// @vitest-environment jsdom
// UiNumberField (plan 40 T-13): Reka NumberField as a labelled spinbutton; arrow, Page and Home/End keys; typed
// values outside the limits are kept and explained; the step buttons are not Tab stops.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, h, ref } from 'vue'
import src from '../../UiNumberField.vue?raw'
import UiNumberField from '../../UiNumberField.vue'
import UiForm from '../../UiForm.vue'
import { tick } from '../wave0a/helpers'

const key = (el: Element, k: string) => el.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true }))

function mountField(props: Record<string, unknown> = {}, attrs: Record<string, unknown> = { 'data-testid': 'f-duration' }) {
  const w = mount(UiNumberField, {
    attachTo: document.body,
    props: {
      modelValue: 30,
      label: 'Duration',
      help: 'How long the meeting lasts.',
      suffix: 'min',
      min: 5,
      max: 60,
      step: 5,
      ...props,
      'onUpdate:modelValue': (v: number | null) => w.setProps({ modelValue: v }),
    },
    attrs,
  })
  return w
}

describe('UiNumberField', () => {
  it('has the Reka and APG links in its header and is no longer a stub', () => {
    expect(src).toContain('https://reka-ui.com/docs/components/number-field')
    expect(src).toContain('https://www.w3.org/WAI/ARIA/apg/patterns/spinbutton/')
    expect(src).toMatch(/from 'reka-ui'/)
    expect(src).not.toContain('STUB')
  })

  it('is a spinbutton named by its label, with value, limits, help and testid on the input', async () => {
    const w = mountField()
    await tick()
    const input = w.get('[data-testid="f-duration"]')
    expect(input.element.tagName).toBe('INPUT')
    expect(input.attributes('role')).toBe('spinbutton')
    expect(input.attributes('aria-valuenow')).toBe('30')
    expect(input.attributes('aria-valuemin')).toBe('5')
    expect(input.attributes('aria-valuemax')).toBe('60')
    expect((input.element as HTMLInputElement).value).toBe('30')
    expect(input.classes()).toContain('tabular-nums')
    const label = w.get('label')
    expect(label.text()).toBe('Duration')
    expect(label.attributes('for')).toBe(input.attributes('id'))
    const help = w.findAll('p').find((p) => p.text() === 'How long the meeting lasts.')!
    expect(input.attributes('aria-describedby')).toContain(help.attributes('id'))
    expect(w.text()).toContain('min')
    w.unmount()
  })

  it('Up and Down step, Page Up and Page Down take 10 steps, Home and End go to the limits', async () => {
    const w = mountField({ max: 300 })
    const input = w.get('input').element as HTMLInputElement
    input.focus()
    const last = () => w.emitted('update:modelValue')!.at(-1)![0]
    key(input, 'ArrowUp')
    await tick()
    expect(last()).toBe(35)
    key(input, 'ArrowDown')
    await tick()
    key(input, 'ArrowDown')
    await tick()
    expect(last()).toBe(25)
    key(input, 'PageUp')
    await tick()
    expect(last()).toBe(75)
    key(input, 'PageDown')
    await tick()
    expect(last()).toBe(25)
    key(input, 'End')
    await tick()
    expect(last()).toBe(300)
    key(input, 'ArrowUp') // never steps past the maximum
    await tick()
    expect(last()).toBe(300)
    key(input, 'Home')
    await tick()
    expect(last()).toBe(5)
    expect(input.getAttribute('aria-valuenow')).toBe('5')
    w.unmount()
  })

  it('the Decrease and Increase buttons are named, are not Tab stops, and stop at the limits', async () => {
    const w = mountField({ modelValue: 60 })
    await tick()
    const dec = w.get('[data-part="decrement"]')
    const inc = w.get('[data-part="increment"]')
    expect(dec.element.tagName).toBe('BUTTON')
    expect(dec.attributes('tabindex')).toBe('-1')
    expect(inc.attributes('tabindex')).toBe('-1')
    expect(dec.attributes('aria-label')).toBeTruthy()
    expect(inc.attributes('aria-label')).toBeTruthy()
    expect(inc.attributes()).toHaveProperty('disabled')
    dec.element.dispatchEvent(new PointerEvent('pointerdown', { button: 0, pointerType: 'mouse', pointerId: 1, bubbles: true, cancelable: true }))
    window.dispatchEvent(new PointerEvent('pointerup', { button: 0, pointerType: 'mouse', pointerId: 1, bubbles: true }))
    await tick()
    expect(w.emitted('update:modelValue')!.at(-1)![0]).toBe(55)
    expect(w.findAll('[tabindex="0"]').length).toBe(1) // only the input
    expect(mountField({ buttons: false }).find('[data-part="increment"]').exists()).toBe(false)
    w.unmount()
  })

  it('keeps a typed value outside the limits and says so once the field is left; empty sends null', async () => {
    const w = mountField()
    const input = w.get('input')
    const el = input.element as HTMLInputElement
    el.focus()
    el.value = '500'
    await input.trigger('input')
    expect(w.text()).not.toContain('Enter 60 or less.') // never while typing
    await input.trigger('blur')
    await tick()
    expect(w.emitted('update:modelValue')!.at(-1)![0]).toBe(500)
    expect(el.value).toBe('500')
    const err = w.findAll('p').find((p) => p.text().includes('Enter 60 or less.'))
    expect(err).toBeTruthy()
    expect(err!.text()).toContain('Error:')
    expect(input.attributes('aria-invalid')).toBe('true')
    expect(input.attributes('aria-describedby')).toContain(err!.attributes('id'))
    expect(err!.attributes('data-testid')).toBe('f-duration-error')
    el.value = ''
    await input.trigger('input')
    await input.trigger('blur')
    await tick()
    expect(w.emitted('update:modelValue')!.at(-1)![0]).toBe(null)
    w.unmount()
  })

  it('a screen error wins; inside a UiForm the field waits for the submit', async () => {
    const w = mountField({ error: 'Pick a length the calendar allows.' })
    expect(w.text()).toContain('Pick a length the calendar allows.')
    w.unmount()

    const Host = defineComponent({
      setup() {
        const n = ref<number | null>(500)
        return () => h(UiForm, {}, () => h(UiNumberField, { modelValue: n.value, label: 'Seats', max: 50, name: 'seats', 'onUpdate:modelValue': (v: number | null) => (n.value = v) }))
      },
    })
    const f = mount(Host, { attachTo: document.body })
    await f.get('input').trigger('blur')
    await tick()
    expect(f.text()).not.toContain('Enter 50 or less.')
    await f.get('form').trigger('submit')
    await tick(60)
    expect(f.text()).toContain('Enter 50 or less.')
    f.unmount()
  })
})
