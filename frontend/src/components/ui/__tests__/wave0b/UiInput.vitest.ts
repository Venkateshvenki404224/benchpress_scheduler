// @vitest-environment jsdom
// Wave 0b (T-11): UiInput keeps today's props and lands every attribute on the native <input>.
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { nextTick } from 'vue'
import UiInput from '../../UiInput.vue'

const mounted: VueWrapper<any>[] = []
afterEach(() => {
  while (mounted.length) mounted.pop()!.unmount()
  document.body.innerHTML = ''
})
function mountInput(props: Record<string, unknown>, attrs: Record<string, unknown> = {}) {
  const w = mount(UiInput, { attachTo: document.body, props, attrs })
  mounted.push(w)
  return w
}

describe('UiInput', () => {
  it('passes data-testid, autocomplete, maxlength, inputmode, placeholder and class to the native input', () => {
    const w = mountInput(
      { modelValue: 'x', label: 'Pulse' },
      { 'data-testid': 'f-pulse', autocomplete: 'off', maxlength: '80', inputmode: 'numeric', placeholder: '60', autocapitalize: 'none', class: 'flex-1' },
    )
    const input = w.find('input')
    expect(input.attributes('data-testid')).toBe('f-pulse')
    expect(input.attributes('autocomplete')).toBe('off')
    expect(input.attributes('maxlength')).toBe('80')
    expect(input.attributes('inputmode')).toBe('numeric')
    expect(input.attributes('placeholder')).toBe('60')
    expect(input.attributes('autocapitalize')).toBe('none')
    expect(input.classes()).toContain('flex-1')
    expect(w.findAll('[data-testid="f-pulse"]')).toHaveLength(1)
  })

  it('label points at the input; help and error are tied with aria-describedby; error sets aria-invalid', async () => {
    const w = mountInput({ modelValue: '', label: 'Short name', help: 'Used in the sidebar.' }, { 'data-testid': 'f-short' })
    await nextTick() // Reka registers the control and the help line on mount, then re-renders the ids
    const input = w.find('input')
    const label = w.find('label')
    expect(label.text()).toBe('Short name')
    expect(label.attributes('for')).toBe(input.attributes('id'))
    const help = w.find('p')
    expect(help.text()).toBe('Used in the sidebar.')
    expect(input.attributes('aria-describedby')).toBe(help.attributes('id'))
    expect(input.attributes('aria-invalid')).toBeUndefined()

    await w.setProps({ error: 'Use 30 characters or fewer.' })
    await nextTick()
    const line = w.find('[data-testid="f-short-error"]')
    expect(line.text()).toBe('Error: Use 30 characters or fewer.')
    expect(input.attributes('aria-invalid')).toBe('true')
    expect(input.attributes('aria-describedby')?.split(' ')).toEqual([help.attributes('id'), line.attributes('id')])

    await w.setProps({ error: '' })
    await new Promise((r) => setTimeout(r, 0)) // Reka Presence removes the line one tick later
    expect(w.find('[data-testid="f-short-error"]').exists()).toBe(false)
    expect(input.attributes('aria-invalid')).toBeUndefined()
  })

  it('keeps today\'s v-model contract: shows modelValue, emits the typed string, never clears what was typed', async () => {
    const w = mountInput({ modelValue: 15, label: 'Minimum notice', 'onUpdate:modelValue': (v: string) => w.setProps({ modelValue: v }) })
    const input = w.find('input')
    expect((input.element as HTMLInputElement).value).toBe('15')
    await input.setValue('45')
    expect(w.emitted('update:modelValue')?.[0]).toEqual(['45'])
    expect((input.element as HTMLInputElement).value).toBe('45')
    await w.setProps({ error: 'Enter 0 or more.' })
    expect((input.element as HTMLInputElement).value).toBe('45')
    await w.setProps({ modelValue: null })
    expect((input.element as HTMLInputElement).value).toBe('')
  })

  it('size="touch" is the 44 px control with 16 px text; sm, md and lg are 32, 36 and 40 px; coarse pointers get 44 px', () => {
    const touch = mountInput({ label: 'Name', size: 'touch' }).find('input')
    expect(touch.classes()).toEqual(expect.arrayContaining(['min-h-11', 'text-md']))
    expect(touch.classes()).not.toContain('text-sm')
    expect(touch.attributes('data-size')).toBe('touch')
    expect(mountInput({ label: 'A', size: 'sm' }).find('input').classes()).toContain('min-h-8')
    const md = mountInput({ label: 'B' }).find('input')
    expect(md.classes()).toEqual(expect.arrayContaining(['min-h-9', 'text-sm', '[@media(pointer:coarse)]:min-h-11', '[@media(pointer:coarse)]:text-md']))
    expect(mountInput({ label: 'C', size: 'lg' }).find('input').classes()).toContain('min-h-10')
  })

  it('keeps icon, suffix, type, id and hideLabel', async () => {
    const w = mountInput({ label: 'Search', hideLabel: true, icon: 'lucide-search', suffix: 'min', type: 'search', id: 'q' })
    await nextTick()
    const input = w.find('input')
    expect(input.attributes('type')).toBe('search')
    expect(input.attributes('id')).toBe('q')
    expect(w.find('label').attributes('for')).toBe('q')
    expect(w.find('label').classes()).toContain('sr-only')
    expect(w.find('.lucide-search').attributes('aria-hidden')).toBe('true')
    expect(input.classes()).toContain('ps-10')
    expect(w.text()).toContain('min')
  })

  it('passes disabled and listeners to the input', async () => {
    expect(mountInput({ label: 'Lead source' }, { disabled: true }).find('input').attributes('disabled')).toBeDefined()
    let blurred = 0
    let entered = 0
    const w = mountInput({ label: 'Lead source' }, { onBlur: () => blurred++, onKeydown: (e: KeyboardEvent) => e.key === 'Enter' && entered++ })
    const input = w.find('input')
    await input.trigger('blur')
    await input.trigger('keydown', { key: 'Enter' })
    expect(blurred).toBe(1)
    expect(entered).toBe(1)
  })
})
