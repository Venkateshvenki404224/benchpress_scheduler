// @vitest-environment jsdom
// A-05 (44-ux.md §2): the rule dialog. Validation on submit with the messages by their fields (and the summary for
// more than three), server field errors by the field (hosts.<i> under the row), event types narrowing the question
// list and the host picker, the host order controls, and the discard question.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: (...a: any[]) => post(...a) }, ApiError: class extends Error {} }))
import RuleDialog from '../RuleDialog.vue'
import type { RuleOptions, RuleRow } from '../model'

const product = { key: 'product', label: 'Which product is this about?', type: 'dropdown', options: ['Hardware', 'Software', 'Billing'] }
const notes = { key: 'notes', label: 'Notes', type: 'short text', options: [] }
const OPTS: RuleOptions = {
  time_zone: 'Asia/Kolkata',
  event_types: [
    { name: 'ET1', title: 'Support call', team_title: 'Demo Sales', is_active: 1, questions: [product, notes], hosts: [{ host: 'H1', display_name: 'Demo Host One' }, { host: 'H2', display_name: 'Demo Host Two' }] },
    { name: 'ET2', title: 'Sales call', team_title: 'Demo Sales', is_active: 0, questions: [notes], hosts: [{ host: 'H3', display_name: 'Demo Host Three' }] },
  ],
}
const RULE: RuleRow = {
  name: 'R1', title: 'Hardware questions', enabled: 1, priority: 10, rule: 'Round Robin',
  event_types: [{ name: 'ET1', title: 'Support call', kind: 'Round robin', is_active: 1 }],
  question_key: 'product', question_label: 'Which product is this about?', question_type: 'dropdown', answer_values: ['Hardware'], days: [],
  hosts: [{ host: 'H1', display_name: 'Demo Host One' }, { host: 'H2', display_name: 'Demo Host Two' }],
  last_host: 'H1', last_host_name: 'Demo Host One',
}

const q = (sel: string) => document.body.querySelector(sel) as HTMLElement | null
const tid = (id: string) => q(`[data-testid="${id}"]`)
let w: VueWrapper | undefined

async function open(rule: RuleRow | null = null) {
  w = mount(RuleDialog, { attachTo: document.body, props: { open: true, rule, options: OPTS } })
  await flushPromises()
  return w
}
async function submit() {
  tid('rf-form')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await flushPromises()
}
function type(testid: string, value: string) {
  const el = tid(testid) as HTMLInputElement
  el.value = value
  el.dispatchEvent(new Event('input', { bubbles: true }))
}
const selectOptions = () => (w!.findComponent({ name: 'UiSelect' }).props('options') as { value: string }[]).map((o) => o.value)
const addOptions = () => (w!.findComponent({ name: 'UiCombobox' }).props('options') as { value: string }[]).map((o) => o.value)

describe('RuleDialog', () => {
  beforeEach(() => {
    get.mockReset().mockResolvedValue(OPTS)
    post.mockReset()
  })
  afterEach(() => {
    w?.unmount()
    w = undefined
    document.body.replaceChildren()
  })

  it('opens with the words of the spec and focus in Rule name', async () => {
    await open()
    expect(tid('rule-dialog')?.textContent).toContain('New assignment rule')
    expect(tid('rf-save')?.textContent).toContain('Create rule')
    expect(get).toHaveBeenCalledWith('admin.get_assignment_rule_options', {})
    // Event type help: the team, and ", off" for a switched-off type.
    expect(tid('rf-event-types')?.textContent).toContain('Demo Sales')
    expect(tid('rf-event-types')?.textContent).toContain('Demo Sales, off')
    expect(tid('rf-days')?.textContent).toContain('Mon')
    expect(q('[data-testid="rf-day-mon"] .sr-only')?.textContent).toBe('Monday')
    expect(tid('rule-dialog')?.textContent).toContain('in the workspace time zone (Asia/Kolkata)')
  })

  it('checks on submit and shows each message by its field, keeping what was typed', async () => {
    await open()
    type('rf-title', 'Hardware')
    await flushPromises()
    await submit()
    expect(post).not.toHaveBeenCalled()
    expect(tid('rf-event-types-error')?.textContent).toContain('Choose at least one event type.')
    expect(tid('rf-host-add-error')?.textContent).toContain('Add at least one host.')
    expect(tid('rf-title-error')).toBeNull()
    expect((tid('rf-title') as HTMLInputElement).value).toBe('Hardware')
    // Two errors: no summary, focus on the first field with one.
    expect(tid('rf-error-summary')).toBeNull()
    expect(document.activeElement?.getAttribute('data-testid')).toBe('rf-et-ET1')
    // Fixing a field clears its message.
    tid('rf-et-ET1')!.click()
    await flushPromises()
    expect(tid('rf-event-types-error')).toBeNull()
  })

  it('shows the summary with a link per field when more than three fields need a change', async () => {
    await open()
    w!.findComponent({ name: 'UiNumberField' }).vm.$emit('update:modelValue', null)
    await flushPromises()
    await submit()
    const sum = tid('rf-error-summary')
    expect(sum?.textContent).toContain('Not saved: 4 fields need a change')
    expect(sum?.textContent).toContain('Rule name: Give the rule a name.')
    expect(sum?.textContent).toContain('Priority: Enter a whole number from 0 to 999.')
    expect(document.activeElement).toBe(sum)
  })

  it('narrows the question list and the host picker to the checked event types', async () => {
    await open()
    const trigger = tid('rf-question')!
    expect(trigger.hasAttribute('disabled') || trigger.hasAttribute('data-disabled')).toBe(true)
    expect(tid('rf-hosts')?.textContent).toContain('Choose an event type first.')
    tid('rf-et-ET1')!.click()
    await flushPromises()
    expect(selectOptions()).toEqual(['', 'notes', 'product'])
    expect(addOptions()).toEqual(['H1', 'H2'])
    tid('rf-et-ET2')!.click()
    await flushPromises()
    expect(selectOptions()).toEqual(['', 'notes'])
    expect(addOptions()).toEqual(['H1', 'H2', 'H3'])
    // A choice question shows its choices as checkboxes; a text question a text box.
    w!.findComponent({ name: 'UiSelect' }).vm.$emit('update:modelValue', 'notes')
    await flushPromises()
    expect(tid('rf-answers-text')).not.toBeNull()
    expect(tid('rf-empty-answer-note')?.textContent).toContain('left empty does not fit')
  })

  it('keeps a question and hosts that no longer fit, and says why', async () => {
    await open(RULE)
    expect(tid('rf-answer-0')?.getAttribute('data-state')).toBe('checked')
    expect(tid('rf-last-host')?.textContent).toContain('Last assigned: Demo Host One. The next booking starts after them.')
    tid('rf-et-ET2')!.click()
    tid('rf-et-ET1')!.click()
    await flushPromises()
    expect(tid('rf-question-error')?.textContent).toContain('This question is not on every chosen event type.')
    expect(tid('rf-host-error-0')?.textContent).toContain('Demo Host One is not a rotating host on the chosen event types.')
    expect(tid('rf-host-0')?.textContent).toContain('Demo Host One')
  })

  it('orders hosts with move up and down, and saves them in that order', async () => {
    post.mockResolvedValue({ ...RULE, hosts: [RULE.hosts[1], RULE.hosts[0]] })
    await open(RULE)
    expect(tid('rf-host-up-0')?.getAttribute('aria-disabled')).toBe('true')
    expect(tid('rf-host-down-1')?.getAttribute('aria-disabled')).toBe('true')
    tid('rf-host-down-0')!.click()
    await flushPromises()
    expect(tid('rf-host-0')?.textContent).toContain('Demo Host Two')
    expect(tid('rf-hosts-status')?.textContent).toContain('Demo Host One is now number 2 of 2.')
    expect(document.activeElement?.getAttribute('data-testid')).toBe('rf-host-down-1')
    // The end button does nothing.
    tid('rf-host-down-1')!.click()
    await flushPromises()
    expect(tid('rf-host-1')?.textContent).toContain('Demo Host One')
    await submit()
    expect(post).toHaveBeenCalledTimes(1)
    const body = post.mock.calls[0][1].rule
    expect(post.mock.calls[0][0]).toBe('admin.save_assignment_rule')
    expect(body).toMatchObject({ name: 'R1', hosts: ['H2', 'H1'], question_key: 'product', answer_values: ['Hardware'], priority: 10, rule: 'Round Robin' })
    expect(w!.emitted('saved')?.[0]?.[0]).toMatchObject({ name: 'R1' })
  })

  it('shows server field errors by their field, hosts.<i> under the row', async () => {
    post.mockRejectedValue(
      Object.assign(new Error('x'), { status: 417, code: 'INVALID', messages: ['x'], data: { fields: { title: 'Another rule has this name. Choose another.', 'hosts.1': 'Demo Host Two is already in the list.' } } }),
    )
    await open(RULE)
    await submit()
    expect(tid('rf-title-error')?.textContent).toContain('Another rule has this name. Choose another.')
    expect(tid('rf-host-error-1')?.textContent).toContain('Demo Host Two is already in the list.')
    expect(document.activeElement?.getAttribute('data-testid')).toBe('rf-title')
    expect(w!.emitted('saved')).toBeUndefined()
  })

  it('says "Not saved" beside the buttons for a refusal that names no field', async () => {
    post.mockRejectedValue(Object.assign(new Error('Rule busy.'), { status: 500, code: null, messages: ['Rule busy.'], data: {} }))
    await open(RULE)
    await submit()
    expect(tid('rf-not-saved')?.textContent).toBe('Not saved. Rule busy.')
  })

  it('asks before closing with changes, and closes at once without', async () => {
    await open(RULE)
    tid('rf-cancel')!.click()
    await flushPromises()
    expect(w!.emitted('update:open')?.[0]).toEqual([false])
    await w!.setProps({ open: false })
    await w!.setProps({ open: true })
    await flushPromises()
    type('rf-title', 'Changed')
    await flushPromises()
    tid('rf-cancel')!.click()
    await flushPromises()
    expect(tid('rf-discard-dialog')?.textContent).toContain('Discard your changes?')
    expect(w!.emitted('update:open')?.length).toBe(1)
    tid('rf-discard-confirm')!.click()
    await flushPromises()
    expect(w!.emitted('update:open')?.[1]).toEqual([false])
  })

  it('shows the options error with Try again when they do not load', async () => {
    get.mockReset().mockRejectedValue(Object.assign(new Error('x'), { status: 500, code: null, messages: [], data: {} }))
    w = mount(RuleDialog, { attachTo: document.body, props: { open: true, rule: null, options: null } })
    await flushPromises()
    expect(tid('rf-options-error')?.textContent).toContain('The rule form did not load')
    get.mockResolvedValue(OPTS)
    tid('rf-retry')!.click()
    await flushPromises()
    expect(tid('rf-title')).not.toBeNull()
  })
})
