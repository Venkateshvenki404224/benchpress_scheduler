// @vitest-environment jsdom
// The language list shared by Settings and AccountForm: Frappe's enabled languages by their own names, a saved one that
// is no longer in the list by its name or code, and the field off with a reason when the list does not load.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
vi.mock('frappe-ui', () => ({
  createResource: (options: { url: string }) => ({ fetch: (params: unknown) => get(options.url, params) }),
}))
import LanguageSelect from '../LanguageSelect.vue'
import { UiSelect } from '@/components/ui'

const FAILED = 'The languages did not load. Reload the page to try again.'
async function show(modelValue: string) {
  const w = mount(LanguageSelect, { props: { modelValue } })
  await flushPromises()
  return w
}

describe('LanguageSelect', () => {
  beforeEach(() => {
    get.mockReset()
    get.mockResolvedValue([
      { language_code: 'fr', language_name: 'Français' },
      { language_code: 'de', language_name: 'Deutsch' },
    ])
  })

  it('says "Site language" when the person has none', async () => {
    const w = await show('')
    expect(w.get('[data-testid=f-language]').text()).toBe('Site language')
  })

  it('lists the languages by their own names and reports the one picked', async () => {
    const w = await show('')
    expect(get).toHaveBeenCalledWith('frappe.translate.get_all_languages', { with_language_name: true })
    expect(w.getComponent(UiSelect).props('options')).toEqual([
      { value: 'de', label: 'Deutsch' },
      { value: 'fr', label: 'Français' },
    ])
    w.getComponent(UiSelect).vm.$emit('update:modelValue', 'de')
    expect(w.emitted('update:modelValue')).toEqual([['de']])
  })

  it.each([
    ['it', 'italiano'],
    ['xx', 'xx'],
  ])('shows a saved language that is not in the list: %s', async (code, shown) => {
    const w = await show(code)
    expect(w.get('[data-testid=f-language]').text()).toBe(shown)
  })

  it.each([
    ['fails', () => get.mockRejectedValue(new Error('down'))],
    ['is not a list', () => get.mockResolvedValue({})],
  ])('is off and says so when the answer %s', async (_name, arrange) => {
    arrange()
    const w = await show('de')
    expect(w.get('[data-testid=f-language]').attributes()).toHaveProperty('disabled')
    expect(w.text()).toContain(FAILED)
  })
})
