// @vitest-environment jsdom
import { describe, expect, it, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { badgeOf, lineOf, relativeTime, type Card } from '../state'
import IntegrationCard from '../IntegrationCard.vue'
import ClientForm from '../ClientForm.vue'
import RedirectUris from '../RedirectUris.vue'
import SecretDialog from '../SecretDialog.vue'

const post = vi.fn()
// A plain function for rejections: vitest's spy would track a rejected promise and report it as an unhandled error.
let rejectWith: unknown = null
vi.mock('@/api', () => ({ api: { get: vi.fn(), post: (...a: any[]) => (rejectWith ? Promise.reject(rejectWith) : post(...a)) }, ApiError: class extends Error {} }))

const card = (o: Partial<Card> = {}): Card => ({ provider: 'google', parts: ['calendar', 'meet', 'mail'], state: 'not_configured', account_label: '', verified_at: null, reason: '', redirect_uris: [], dc: '', notes: '', ...o })

describe('state words', () => {
  it('prints Connected only for state connected', () => {
    for (const s of ['not_configured', 'not_connected', 'needs_reauth', 'error', 'ready', 'weird', '']) expect(badgeOf(s).label).not.toBe('Connected')
    expect(badgeOf('connected').label).toBe('Connected')
    expect(badgeOf('needs_reauth').label).toBe('Sign in again')
  })
  it('lines never say Connected and relative time works', () => {
    for (const s of ['not_configured', 'not_connected', 'needs_reauth', 'error', 'ready']) expect(lineOf(card({ state: s }), true)).not.toMatch(/Connected/)
    expect(lineOf(card({ state: 'not_configured' }), false)).toBe('An admin needs to add the keys first.')
    const now = Date.parse('2026-12-04T10:00:00Z')
    expect(relativeTime('2026-12-04T08:00:00Z', now)).toMatch(/2 hours ago/)
  })
})

describe('components', () => {
  beforeEach(() => post.mockReset())
  it('card badge follows state', () => {
    const w = mount(IntegrationCard, { props: { card: card({ state: 'not_configured' }), isAdmin: true } })
    expect(w.get('[data-testid=card-badge]').text()).toBe('Not configured')
    expect(w.text()).not.toContain('Connected')
  })
  it('client form is write-only and sends dc for Zoho', async () => {
    post.mockResolvedValue(card({ provider: 'zoho', state: 'not_connected' }))
    const w = mount(ClientForm, { props: { card: card({ provider: 'zoho', dc: 'in', state: 'not_connected' }) }, attachTo: document.body })
    expect((w.get('[data-testid=client-secret]').element as HTMLInputElement).value).toBe('')
    expect(w.get('[data-testid=client-secret]').attributes('type')).toBe('password')
    await w.get('[data-testid=client-id]').setValue('FAKE-ID')
    await w.get('[data-testid=client-secret]').setValue('FAKE-SECRET')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('integrations.save_zoho_client', { client_id: 'FAKE-ID', client_secret: 'FAKE-SECRET', dc: 'in' })
    expect((w.get('[data-testid=client-secret]').element as HTMLInputElement).value).toBe('')
    w.unmount()
  })
  it('client form refuses empty fields', async () => {
    const w = mount(ClientForm, { props: { card: card() } })
    await w.get('form').trigger('submit')
    expect(post).not.toHaveBeenCalled()
    expect(w.find('[data-testid=client-error]').exists()).toBe(true)
  })
  it('lists every redirect address', () => {
    const w = mount(RedirectUris, { props: { heading: 'R', uris: ['https://a/x', 'https://a/y', 'https://a/z'] } })
    expect(w.findAll('[data-testid=redirect-uri]').length).toBe(3)
    expect(w.findAll('[data-testid=copy-redirect]').length).toBe(3)
  })
  it('secret dialog shows the value it is given', async () => {
    mount(SecretDialog, { props: { open: true, secret: 'whsec_FAKE' }, attachTo: document.body })
    await flushPromises()
    expect((document.querySelector('[data-testid=secret-value]') as HTMLInputElement).value).toBe('whsec_FAKE')
  })
})

describe('Zoho CRM settings panel', () => {
  beforeEach(() => post.mockReset())
  it('shows the three modes, a note when Zoho is not linked, and saves through save_crm_settings', async () => {
    const { default: CrmSettings } = await import('../CrmSettings.vue')
    post.mockResolvedValue({ crm_record_type: 'Contact and Account', crm_lead_source: 'Web', crm_trigger_workflows: 0, crm_cancel_action: 'Mark cancelled' })
    const w = mount(CrmSettings, { props: { settings: { crm_record_type: 'Lead', crm_lead_source: 'Web', crm_trigger_workflows: 0, crm_cancel_action: 'Mark cancelled' }, linked: false }, attachTo: document.body })
    expect(w.get('[data-testid=crm-settings-note]').text()).toMatch(/once you link Zoho/)
    expect(w.text()).toContain('Contact and Account')
    expect(w.text()).toContain('We find or create the company')
    expect(w.findAll('[role=radio]').length).toBe(3)
    await w.findAll('[role=radio]')[2].trigger('click')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('integrations.save_crm_settings', { settings: { crm_record_type: 'Contact and Account', crm_lead_source: 'Web', crm_trigger_workflows: 0, crm_cancel_action: 'Mark cancelled' } })
    expect(w.emitted('saved')).toBeTruthy()
    w.unmount()
  })
  it('hides the note when linked and shows a server field error', async () => {
    const { default: CrmSettings } = await import('../CrmSettings.vue')
    rejectWith = Object.assign(new Error('Enter a lead source of up to 80 characters.'), { data: { fields: ['crm_lead_source'] } })
    const w = mount(CrmSettings, { props: { settings: null, linked: true }, attachTo: document.body })
    expect(w.find('[data-testid=crm-settings-note]').exists()).toBe(false)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(w.text()).toContain('Enter a lead source of up to 80 characters.')
    rejectWith = null
    w.unmount()
  })
})
