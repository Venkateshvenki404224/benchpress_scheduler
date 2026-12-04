// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { reactive } from 'vue'
import { blankForm, embedPath, fromServer, previewPath, questionKey, serverFieldErrors, slugify, tabOf, toPayload, validate } from '../model'
import { eventTemplates } from '@/lib/templates'
import QuestionEditor from '../QuestionEditor.vue'
import LocationTab from '../LocationTab.vue'
import ColorSwatches from '../ColorSwatches.vue'
import ShareTab from '../ShareTab.vue'

const tick = () => new Promise((r) => setTimeout(r, 30))

describe('model', () => {
  it('slugify and question keys', () => {
    expect(slugify('Sales demo (30 min)!')).toBe('sales-demo-30-min')
    expect(questionKey('Company name', [])).toBe('company_name')
    expect(questionKey('Company name', ['company_name'])).toBe('company_name_2')
    expect(questionKey('Email', [])).toBe('q_email')
  })
  it('maps stub field names and drops nothing the editor needs', () => {
    const f = fromServer({ name: 'ET-1', title: 'A', slug: 'a-b', buffer_after_minutes: 10, minimum_notice_minutes: 240, max_days_ahead: 60, daily_limit: 3, location_text: 'x', questions: [{ key: 'k', label: 'K', type: 'Text', required: 1 }], color: '#e2751a' })
    expect(f.buffer_after_min).toBe(10)
    expect(f.min_notice_minutes).toBe(240)
    expect(f.window_days).toBe(60)
    expect(f.max_per_day).toBe(3)
    expect(f.location_value).toBe('x')
    expect(f.questions[0]).toMatchObject({ type: 'short text', required: true })
    expect(f.color).toBe('#E2751A')
  })
  it('payload has 0/1 flags, no display fields, hosts only for team types', () => {
    const f = { ...blankForm(), title: ' T ', slug: 'tt-x', hosts: [{ host: 'H1', display_name: 'Ana', role: 'Rotating' as const, priority: 'High' as const, weight: 100 }] }
    const p = toPayload(f)
    expect(p.title).toBe('T')
    expect(p.is_active).toBe(1)
    expect(p.hosts).toEqual([])
    expect(p.name).toBeUndefined()
    const t = toPayload({ ...f, owner_kind: 'Team', team: 'TM1', name: 'ET-1' })
    expect(t.hosts).toEqual([{ host: 'H1', role: 'Rotating', priority: 'High', weight: 100 }])
    expect(t.team).toBe('TM1')
    expect(t.name).toBe('ET-1')
  })
  it('validates and maps errors to tabs', () => {
    const f = { ...blankForm(), title: '', slug: 'A', color: 'blue', location_type: 'Custom link' as const, buffer_after_min: 500 }
    const e = validate(f)
    expect(Object.keys(e)).toEqual(expect.arrayContaining(['title', 'slug', 'color', 'location_value', 'buffer_after_min']))
    expect(tabOf('buffer_after_min')).toBe('limits')
    expect(tabOf('location_value')).toBe('location')
    expect(tabOf('questions.0.label')).toBe('questions')
    expect(tabOf('hosts')).toBe('team')
    expect(tabOf('slug')).toBe('details')
    expect(validate({ ...blankForm(), title: 'Ok', slug: 'ok-one' })).toEqual({})
  })
  it('choice questions need a choice; round robin needs a host', () => {
    const f = { ...blankForm(), title: 'Ok', slug: 'ok-one', owner_kind: 'Team' as const, team: 'T', kind: 'Round robin' as const, questions: [{ key: 'q', label: 'Q', type: 'radio' as const, required: false, options: '' }] }
    const e = validate(f)
    expect(e['questions.0.options']).toBeTruthy()
    expect(e.hosts).toBeTruthy()
  })
  it('server INVALID maps every named field', () => {
    expect(serverFieldErrors({ messages: ['That link name is taken.'], data: { fields: ['slug'] } })).toEqual({ slug: 'That link name is taken.' })
    expect(serverFieldErrors({ message: 'You already have an event type with this slug.' })).toEqual({ slug: 'You already have an event type with this slug.' })
    expect(serverFieldErrors({ message: 'Nope' })).toEqual({})
  })
  it('embed and preview paths', () => {
    expect(embedPath('/book/h/ana/intro')).toBe('/book/e/h/ana/intro')
    expect(previewPath('/book/h/ana/intro')).toBe('/book/h/ana/intro?preview=1')
  })
})

describe('templates', () => {
  it('has Sales demo (30 min) and at least three more, and each validates once titled', () => {
    const t = eventTemplates()
    expect(t.length).toBeGreaterThanOrEqual(4)
    const sales = t.find((x) => x.id === 'sales-demo')!
    expect(sales.label).toBe('Sales demo (30 min)')
    expect(sales.form.duration_minutes).toBe(30)
    expect(sales.form.name).toBe('')
    for (const x of t) expect(Object.keys(validate({ ...x.form, owner_kind: 'Host', team: '', kind: 'One-on-one' }))).toEqual([])
  })
})

describe('QuestionEditor', () => {
  it('adds, orders, flags required and edits choices', async () => {
    const form = reactive(blankForm())
    const w = mount(QuestionEditor, { attachTo: document.body, props: { form, errors: {} } })
    expect(w.find('[data-testid="fixed-name"]').exists()).toBe(true)
    expect(w.find('[data-testid="questions-empty"]').exists()).toBe(true)
    await w.find('[data-testid="add-question"]').trigger('click')
    await w.find('[data-testid="add-question"]').trigger('click')
    expect(form.questions.length).toBe(2)
    await w.find('[data-testid="q-label-0"]').setValue('Company')
    await w.find('[data-testid="q-label-1"]').setValue('Topic')
    expect(form.questions.map((q) => q.key)).toEqual(['company', 'topic'])
    await w.find('[data-testid="q-down-0"]').trigger('click')
    expect(form.questions.map((q) => q.label)).toEqual(['Topic', 'Company'])
    form.questions[0].type = 'radio'
    await tick()
    expect(w.find('[data-testid="q-options-0"]').exists()).toBe(true)
    await w.find('[data-testid="q-add-option-0"]').trigger('click')
    await w.find('[data-testid="q-option-0-0"]').setValue('A')
    await w.find('[data-testid="q-option-0-1"]').setValue('B')
    expect(form.questions[0].options).toBe('A\nB')
    await w.find('[data-testid="q-remove-1"]').trigger('click')
    expect(form.questions.length).toBe(1)
    w.unmount()
  })
})

describe('LocationTab', () => {
  it('disables Google Meet and Zoho Meeting with Connect first; Jitsi says no setup', async () => {
    const form = reactive(blankForm())
    const w = mount(LocationTab, { attachTo: document.body, props: { form, errors: {}, options: [{ type: 'Jitsi', selectable: true }, { type: 'Google Meet', selectable: false, reason: 'x' }] }, global: { stubs: { RouterLink: true } } })
    const radios = w.findAll('[role="radio"]')
    expect(radios.length).toBe(6)
    const byText = (t: string) => radios.find((r) => r.text().includes(t))!
    expect(byText('Jitsi').text()).toContain('No setup needed')
    for (const t of ['Google Meet', 'Zoho Meeting']) {
      const r = byText(t)
      expect(r.attributes('disabled')).toBeDefined()
      expect(r.text()).toContain('Connect first')
      expect(r.text()).toContain('on the Integrations page')
    }
    expect(byText('Custom link').attributes('disabled')).toBeUndefined()
    w.unmount()
  })
  it('enables Google Meet when the server says so', () => {
    const form = reactive(blankForm())
    const w = mount(LocationTab, { props: { form, errors: {}, options: [{ type: 'Google Meet', selectable: true }] }, global: { stubs: { RouterLink: true } } })
    expect(w.findAll('[role="radio"]').find((r) => r.text().includes('Google Meet'))!.attributes('disabled')).toBeUndefined()
    expect(w.findAll('[role="radio"]').find((r) => r.text().includes('Zoho Meeting'))!.attributes('disabled')).toBeDefined()
  })
})

describe('ColorSwatches', () => {
  it('uses radios and a hex field, no native colour input', async () => {
    const w = mount(ColorSwatches, { props: { modelValue: '#4361EE' } })
    expect(w.findAll('[role="radio"]').length).toBe(8)
    expect(w.find('input[type="color"]').exists()).toBe(false)
    await w.find('[data-testid="color-hex"]').setValue('e2751a')
    expect(w.emitted('update:modelValue')!.at(-1)).toEqual(['#E2751A'])
    await w.find('[data-testid="color-hex"]').setValue('zzz')
    expect(w.text()).toContain('Enter a colour like #4361EE.')
  })
})

describe('ShareTab', () => {
  it('shows the link and an embed snippet', () => {
    const form = reactive({ ...blankForm(), url: '/book/h/ana/intro', name: 'ET-1' })
    const w = mount(ShareTab, { props: { form } })
    expect((w.find('[data-testid="share-link"]').element as HTMLInputElement).value).toContain('/book/h/ana/intro')
    const code = (w.find('[data-testid="share-embed"]').element as HTMLTextAreaElement).value
    expect(code).toContain('data-benchpress-inline')
    expect(code).toContain('/book/e/h/ana/intro')
    expect(code).toContain('embed.js')
  })
})
