// @vitest-environment jsdom
// Wave 0b (T-11): UiField (FieldRoot, FieldLabel, FieldDescription, FieldError) around a UiInput or UiTextarea.
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { defineComponent, h, nextTick, ref } from 'vue'
import UiField from '../../UiField.vue'
import UiForm from '../../UiForm.vue'
import UiInput from '../../UiInput.vue'
import UiTextarea from '../../UiTextarea.vue'

const mounted: VueWrapper<any>[] = []
afterEach(() => {
  while (mounted.length) mounted.pop()!.unmount()
  document.body.innerHTML = ''
})

describe('UiField', () => {
  it('wraps one UiInput: one label, the field owns the words, the input renders the control only', async () => {
    const v = ref('')
    const W = defineComponent({
      setup: () => () =>
        h(UiField, { label: 'Company', help: 'As it appears on invoices.', name: 'company', optional: true }, () =>
          h(UiInput, { modelValue: v.value, 'onUpdate:modelValue': (x: string) => (v.value = x), 'data-testid': 'bf-q-company' }),
        ),
    })
    const w = mount(W, { attachTo: document.body })
    mounted.push(w)
    await nextTick()
    expect(w.findAll('label')).toHaveLength(1)
    expect(w.find('label').text()).toBe('Company (optional)')
    const input = w.find('input')
    expect(w.find('label').attributes('for')).toBe(input.attributes('id'))
    expect(input.attributes('name')).toBe('company')
    expect(input.attributes('aria-describedby')).toBe(w.find('p').attributes('id'))
    await input.setValue('Demo Co')
    expect(v.value).toBe('Demo Co')
  })

  it('a second control inside the same UiField builds its own field (no shared ids)', () => {
    const W = defineComponent({
      setup: () => () => h(UiField, { label: 'Range' }, () => [h(UiInput, { label: 'From' }), h(UiInput, { label: 'To' })]),
    })
    const w = mount(W, { attachTo: document.body })
    mounted.push(w)
    const inputs = w.findAll('input')
    expect(inputs).toHaveLength(2)
    expect(inputs[0].attributes('id')).not.toBe(inputs[1].attributes('id'))
    expect(w.findAll('label').map((l) => l.text())).toEqual(['Range', 'To'])
  })

  it('maps native problems to plain words through __() (never the browser text) and names the error line after the control testid', async () => {
    const W = defineComponent({
      setup: () => () =>
        h(UiForm, null, () => [
          h(UiInput, { name: 'email', label: 'Email', type: 'email', required: true, requiredMessage: 'Enter your email address.', 'data-testid': 'bf-email' }),
          h(UiTextarea, { name: 'notes', label: 'Notes', 'data-testid': 'bf-notes', minlength: '5' }),
        ]),
    })
    const w = mount(W, { attachTo: document.body })
    mounted.push(w)
    await w.find('form').trigger('submit')
    await nextTick()
    expect(w.find('[data-testid="bf-email-error"]').text()).toBe('Error: Enter your email address.')
    await w.find('input').setValue('asha')
    await w.find('input').trigger('blur')
    await nextTick()
    expect(w.find('[data-testid="bf-email-error"]').text()).toBe('Error: Enter an email address like name@example.com.')
  })

  it('custom validate messages win over native ones; a disabled field is never invalid', async () => {
    const W = defineComponent({
      props: { off: Boolean },
      setup: (p) => () =>
        h(UiForm, null, () =>
          h(UiField, { name: 'code', label: 'Code', disabled: p.off, validate: (x: unknown) => (x === '42' ? undefined : 'Enter 42.') }, () =>
            h(UiInput, { 'data-testid': 'code' }),
          ),
        ),
    })
    const w = mount(W, { attachTo: document.body })
    mounted.push(w)
    await w.find('form').trigger('submit')
    await nextTick()
    expect(w.find('[data-testid="code-error"]').text()).toBe('Error: Enter 42.')
    await w.setProps({ off: true })
    await new Promise((r) => setTimeout(r, 0)) // Reka Presence removes the line one tick later
    expect(w.find('[data-testid="code-error"]').exists()).toBe(false)
    expect(w.find('input').attributes('disabled')).toBeDefined()
  })
})
