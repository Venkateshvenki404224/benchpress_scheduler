// @vitest-environment jsdom
// Wave 0b (T-11): UiTextarea, FieldControl as-child on the native <textarea>.
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { nextTick } from 'vue'
import UiTextarea from '../../UiTextarea.vue'

const mounted: VueWrapper<any>[] = []
afterEach(() => {
  while (mounted.length) mounted.pop()!.unmount()
  document.body.innerHTML = ''
})

describe('UiTextarea', () => {
  it('renders a labelled native textarea with rows and passes attributes to it', async () => {
    const w = mount(UiTextarea, {
      attachTo: document.body,
      props: { modelValue: 'Hello', label: 'Notes', rows: 6, help: 'Shown to the host only.' },
      attrs: { 'data-testid': 'bf-notes', maxlength: '1000', placeholder: 'Anything to add' },
    })
    mounted.push(w)
    await nextTick()
    const ta = w.find('textarea')
    expect((ta.element as HTMLTextAreaElement).value).toBe('Hello')
    expect(ta.attributes('rows')).toBe('6')
    expect(ta.attributes('data-testid')).toBe('bf-notes')
    expect(ta.attributes('maxlength')).toBe('1000')
    expect(ta.attributes('placeholder')).toBe('Anything to add')
    expect(w.find('label').attributes('for')).toBe(ta.attributes('id'))
    expect(ta.attributes('aria-describedby')).toBe(w.find('p').attributes('id'))
    expect(ta.classes()).toContain('resize-y')
    expect(w.findAll('[data-testid="bf-notes"]')).toHaveLength(1)
  })

  it('emits the typed text, keeps it on error and ties the error line', async () => {
    const w = mount(UiTextarea, {
      attachTo: document.body,
      props: { modelValue: '', label: 'Reason', 'onUpdate:modelValue': (v: string) => w.setProps({ modelValue: v }) },
      attrs: { 'data-testid': 'cancel-reason' },
    })
    mounted.push(w)
    const ta = w.find('textarea')
    await ta.setValue('Line one\nLine two')
    expect(w.emitted('update:modelValue')?.[0]).toEqual(['Line one\nLine two'])
    await w.setProps({ error: 'Use 500 characters or fewer.' })
    await nextTick()
    const line = w.find('[data-testid="cancel-reason-error"]')
    expect(line.text()).toBe('Error: Use 500 characters or fewer.')
    expect(ta.attributes('aria-invalid')).toBe('true')
    expect(ta.attributes('aria-describedby')).toBe(line.attributes('id'))
    expect((ta.element as HTMLTextAreaElement).value).toBe('Line one\nLine two')
  })

  it('size="touch" gives 16 px text and a 44 px minimum', () => {
    const w = mount(UiTextarea, { props: { label: 'Notes', size: 'touch' } })
    mounted.push(w)
    expect(w.find('textarea').classes()).toEqual(expect.arrayContaining(['min-h-11', 'text-md']))
  })
})
