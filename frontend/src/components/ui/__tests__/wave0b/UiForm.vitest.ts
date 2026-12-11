// @vitest-environment jsdom
// Wave 0b (T-11): UiForm on Reka FormRoot. The FIRST test settles 31 section 2.5.3 / plan 40 UNVERIFIED item:
// FieldRoot follows a run-time change of the form's validationMode, so UiForm's "onSubmit, then onBlur" switch
// works on Reka itself and the fallback (UiForm validating by hand) is not needed.
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { defineComponent, h, nextTick, ref } from 'vue'
import { FieldControl, FieldError, FieldRoot, FormRoot } from 'reka-ui'
import FormHarness from './FormHarness.vue'
import { fieldErrorsFrom, normaliseErrors } from '../../UiForm.vue'

const tick = () => new Promise((r) => setTimeout(r, 0))
const mounted: VueWrapper<any>[] = []
afterEach(() => {
  while (mounted.length) mounted.pop()!.unmount()
  document.body.innerHTML = ''
})
function mountHarness(props: Record<string, unknown> = {}) {
  const w = mount(FormHarness, { attachTo: document.body, props })
  mounted.push(w)
  return w
}
const err = (w: VueWrapper<any>, id: string) => w.find(`[data-testid="${id}-error"]`)

describe('Reka FieldRoot follows a run-time validationMode change (31 section 2.5.3)', () => {
  it('does not check on blur in onSubmit mode, then does once the mode becomes onBlur, then on change in onChange', async () => {
    const mode = ref<'onSubmit' | 'onBlur' | 'onChange'>('onSubmit')
    const Probe = defineComponent({
      setup() {
        return () =>
          h(FormRoot, { validationMode: mode.value }, () =>
            h(FieldRoot, { name: 'x', validate: (v: unknown) => (String(v ?? '').length < 3 ? 'short' : undefined) }, () => [
              h(FieldControl, { 'data-testid': 'x' }),
              h(FieldError, { 'data-testid': 'x-err' }),
            ]),
          )
      },
    })
    const w = mount(Probe, { attachTo: document.body })
    mounted.push(w)
    const input = w.find('[data-testid="x"]')

    await input.setValue('ab')
    await input.trigger('blur')
    await nextTick()
    expect(input.attributes('data-invalid')).toBeUndefined()
    expect(w.find('[data-testid="x-err"]').exists()).toBe(false)

    mode.value = 'onBlur' // the change UiForm makes after a failed submit
    await nextTick()
    await input.setValue('a')
    await nextTick()
    expect(w.find('[data-testid="x-err"]').exists()).toBe(false) // not while typing
    await input.trigger('blur')
    await nextTick()
    expect(input.attributes('data-invalid')).toBe('')
    expect(w.find('[data-testid="x-err"]').text()).toBe('short')

    mode.value = 'onChange'
    await nextTick()
    await input.setValue('abcd')
    await nextTick()
    expect(input.attributes('data-invalid')).toBeUndefined()
  })
})

describe('UiForm: on submit, then when a field is left, never while typing', () => {
  it('checks nothing before the first submit', async () => {
    const w = mountHarness()
    const title = w.find('[data-testid="t-title"]')
    await title.setValue('a')
    await title.trigger('blur')
    await nextTick()
    expect(err(w, 't-title').exists()).toBe(false)
    expect(title.attributes('aria-invalid')).toBeUndefined()
  })

  it('a failed submit shows the message by the field, ties it with aria-describedby, focuses the first wrong field (short form) and keeps typed values', async () => {
    const w = mountHarness()
    await w.find('[data-testid="t-slug"]').setValue('my-link')
    await w.find('form').trigger('submit')
    await nextTick()

    expect(w.emitted('saved')).toBeUndefined()
    expect(w.emitted('invalid')?.[0][0]).toEqual([{ name: 'title', label: 'Title', messages: ['Enter a title.'] }])
    const title = w.find('[data-testid="t-title"]')
    const line = err(w, 't-title')
    expect(line.exists()).toBe(true)
    expect(line.text()).toContain('Enter a title.')
    expect(line.text()).toMatch(/^Error:/) // not by colour alone: a hidden "Error:" starts the line
    expect(title.attributes('aria-invalid')).toBe('true')
    expect(title.attributes('aria-describedby')?.split(' ')).toContain(line.attributes('id'))
    expect(document.activeElement).toBe(title.element)
    expect(w.find('[data-testid="tf-summary"]').exists()).toBe(false) // 2 fields: no summary
    expect((w.find('[data-testid="t-slug"]').element as HTMLInputElement).value).toBe('my-link')
  })

  it('after a failed submit: typing adds no message, leaving the field checks it again', async () => {
    const w = mountHarness()
    await w.find('form').trigger('submit')
    await nextTick()
    const title = w.find('[data-testid="t-title"]')
    expect(err(w, 't-title').text()).toContain('Enter a title.')

    await title.setValue('a')
    await nextTick()
    expect(err(w, 't-title').exists()).toBe(false) // never a new message while typing
    await title.setValue('ab')
    await nextTick()
    expect(err(w, 't-title').exists()).toBe(false)

    await title.trigger('blur')
    await nextTick()
    expect(err(w, 't-title').text()).toContain('Use at least 3 letters.')
    expect((title.element as HTMLInputElement).value).toBe('ab')

    await title.setValue('abc')
    await title.trigger('blur')
    await nextTick()
    expect(err(w, 't-title').exists()).toBe(false)
    await w.find('form').trigger('submit')
    expect(w.emitted('saved')?.[0][0]).toMatchObject({ title: 'abc' })
  })

  it('a form with more than 3 fields shows a summary that takes focus; a summary line focuses its field', async () => {
    const w = mountHarness({ many: true })
    await w.find('[data-testid="t-email"]').setValue('not-an-address')
    await w.find('form').trigger('submit')
    await nextTick()
    await tick()

    const summary = w.find('[data-testid="tf-summary"]')
    expect(summary.exists()).toBe(true)
    expect(document.activeElement).toBe(summary.element)
    expect(summary.attributes('tabindex')).toBe('-1')
    const links = summary.findAll('a')
    expect(links.map((a) => a.text())).toEqual(['Title: Enter a title.', 'Email: Enter an email address like name@example.com.'])
    expect(err(w, 't-email').text()).toContain('Enter an email address like name@example.com.')

    await links[1].trigger('click')
    expect(document.activeElement).toBe(w.find('[data-testid="t-email"]').element)
    expect((w.find('[data-testid="t-email"]').element as HTMLInputElement).value).toBe('not-an-address')
  })
})

describe('UiForm: server errors land on the right field and clear when that field is edited', () => {
  it('list form (api/_common.py:83-85): data.fields = [names] with the message in messages[0]', async () => {
    const w = mountHarness()
    await w.find('[data-testid="t-title"]').setValue('Intro call')
    await w.find('[data-testid="t-slug"]').setValue('intro')
    await w.find('form').trigger('submit')
    expect(w.emitted('saved')).toHaveLength(1)

    await w.setProps({ serverError: { status: 417, code: 'INVALID', data: { fields: ['slug'] }, messages: ['That link name is taken. Pick another.'] } })
    await nextTick()
    await tick()
    const slug = w.find('[data-testid="t-slug"]')
    expect(err(w, 't-slug').text()).toContain('That link name is taken. Pick another.')
    expect(err(w, 't-title').exists()).toBe(false)
    expect(slug.attributes('aria-invalid')).toBe('true')
    expect(slug.attributes('aria-describedby')?.split(' ')).toContain(err(w, 't-slug').attributes('id'))
    expect(document.activeElement).toBe(slug.element) // short form: focus on the field the server named
    expect((slug.element as HTMLInputElement).value).toBe('intro')

    await slug.setValue('intro-2')
    await nextTick()
    expect(err(w, 't-slug').exists()).toBe(false)
    expect(slug.attributes('aria-invalid')).toBeUndefined()
  })

  it('dict form (api/admin.py:73-89): data.fields = {name: message}; editing one field clears only that one', async () => {
    const w = mountHarness({ many: true })
    await w.find('[data-testid="t-title"]').setValue('Intro call')
    await w.find('form').trigger('submit')
    expect(w.emitted('saved')).toHaveLength(1)

    await w.setProps({
      serverError: { status: 417, code: 'INVALID', data: { fields: { email: 'That address already has an account.', slug: '' } }, messages: ['That address already has an account.'] },
    })
    await nextTick()
    await tick()
    expect(err(w, 't-email').text()).toContain('That address already has an account.')
    expect(err(w, 't-slug').text()).toContain('Check this answer and try again.') // named without a message
    expect(document.activeElement).toBe(w.find('[data-testid="tf-summary"]').element) // 4 fields: the summary

    await w.find('[data-testid="t-email"]').setValue('demo.host4@example.com')
    await nextTick()
    expect(err(w, 't-email').exists()).toBe(false)
    expect(err(w, 't-slug').exists()).toBe(true)

    // A new submit re-checks: what the server said last time does not block it.
    await w.find('form').trigger('submit')
    expect(w.emitted('saved')).toHaveLength(2)
    expect(err(w, 't-slug').exists()).toBe(false)
  })

  it("the screen's own errors prop shows by the field and clears on edit", async () => {
    const w = mountHarness({ errors: { slug: 'Use letters, numbers and dashes.' } })
    await nextTick()
    expect(err(w, 't-slug').text()).toContain('Use letters, numbers and dashes.')
    await w.find('[data-testid="t-slug"]').setValue('ok-now')
    await nextTick()
    expect(err(w, 't-slug').exists()).toBe(false)
  })

  it('fieldErrorsFrom and normaliseErrors read both shapes', () => {
    expect(fieldErrorsFrom({ data: { fields: ['slug', 'title'] }, messages: ['Taken.'] })).toEqual({ slug: ['Taken.'], title: ['Taken.'] })
    expect(fieldErrorsFrom({ data: { fields: ['slug'] }, message: 'From message.' })).toEqual({ slug: ['From message.'] })
    expect(fieldErrorsFrom({ data: { fields: ['slug'] } }, 'Fallback.')).toEqual({ slug: ['Fallback.'] })
    expect(fieldErrorsFrom({ data: { fields: { email: 'Bad.', tz: ['One.', 'Two.'] } } })).toEqual({ email: ['Bad.'], tz: ['One.', 'Two.'] })
    expect(fieldErrorsFrom(new Error('no fields'))).toEqual({})
    expect(fieldErrorsFrom(null)).toEqual({})
    expect(normaliseErrors({ a: 'x', b: '', c: undefined, d: ['y'] })).toEqual({ a: ['x'], d: ['y'] })
  })
})
