// @vitest-environment jsdom
// Settings > System (owner, 12 Dec 2026): what was Desk-only, for Benchpress staff only. The secret key is never filled
// in; the group is hidden from a Scheduler admin.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: (...a: any[]) => post(...a) }, ApiError: class {} }))
import SystemSettings from './SystemSettings.vue'
import { settingsGroups } from '@/lib/settings'

const SYSTEM = { jitsi_base_url: 'https://meet.jit.si', pending_expiry_hours: 48, turnstile_site_key: '0x4FAKE', has_turnstile_secret: true, bot_check_on: true }
const ADMINS = [{ user: 'arjun@example.com', full_name: 'Arjun Rao', email: 'arjun@example.com', is_host: false, signed_in: true, is_you: false }]

async function show() {
  get.mockImplementation((url: string) => Promise.resolve(url === 'system.list_admins' ? ADMINS : SYSTEM))
  const w = mount(SystemSettings, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}

describe('Settings > System', () => {
  beforeEach(() => {
    get.mockReset()
    post.mockReset()
  })

  it('shows the saved values, never the secret, and saves the form', async () => {
    const w = await show()
    expect(w.get('[data-testid=bot-check-state]').text()).toBe('On')
    expect((w.get('[data-testid=f-turnstile-site]').element as HTMLInputElement).value).toBe('0x4FAKE')
    expect((w.get('[data-testid=f-turnstile-secret]').element as HTMLInputElement).value).toBe('')
    expect(w.text()).toContain('A secret key is saved')
    await w.get('[data-testid=f-expiry]').setValue('24')
    post.mockResolvedValueOnce({ ...SYSTEM, pending_expiry_hours: 24 })
    await w.get('[data-testid=system-form]').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('system.save_system_settings', {
      settings: { jitsi_base_url: 'https://meet.jit.si', pending_expiry_hours: '24', turnstile_site_key: '0x4FAKE', turnstile_secret_key: '' },
    })
    expect(w.get('[data-testid=system-saved]').text()).toBe('Saved')
  })

  it('lists the admins and adds one by email', async () => {
    const w = await show()
    expect(w.get('[data-testid=admins-list]').text()).toContain('Arjun Rao')
    post.mockResolvedValueOnce({ admins: [...ADMINS, { ...ADMINS[0], user: 'nina@example.com', full_name: 'Nina Park', email: 'nina@example.com', signed_in: false }], welcome_mail_queued: true })
    await w.get('[data-testid=admin-add-email]').setValue('nina@example.com')
    await w.get('[data-testid=admin-add-name]').setValue('Nina Park')
    await w.get('[data-testid=admin-add-form]').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('system.add_admin', { email: 'nina@example.com', full_name: 'Nina Park' })
    expect(w.get('[data-testid=admin-added]').text()).toContain('gets an email to set a password')
    expect(w.get('[data-testid=admins-list]').text()).toContain('Not signed in yet')
  })

  it('the System group is for Benchpress staff only', () => {
    const keys = (admin: boolean, staff: boolean) => settingsGroups(admin, staff).flatMap((g) => g.sections.map((s) => s.key))
    expect(keys(true, true)).toContain('system')
    expect(keys(true, false)).not.toContain('system')
    expect(keys(false, false)).not.toContain('system')
    expect(keys(true, false)).toContain('email')
  })
})

// login-agent: "Allow people to create an account" and "Show the product page at the site address" save on their own.
describe('Settings > System: sign-in and the site address', () => {
  beforeEach(() => {
    get.mockReset()
    post.mockReset()
  })

  it('each switch saves only its own key and shows the saved state', async () => {
    get.mockImplementation((url: string) =>
      Promise.resolve(url === 'system.list_admins' ? ADMINS : { ...SYSTEM, allow_signup: false, show_product_page: false }),
    )
    const w = mount(SystemSettings, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
    await flushPromises()
    expect(w.get('[data-testid=sw-signup]').attributes('aria-checked')).toBe('false')
    expect(w.get('[data-testid=sw-product]').attributes('aria-checked')).toBe('false')
    expect(w.text()).toContain('A new account cannot open Scheduler')
    post.mockResolvedValueOnce({ ...SYSTEM, allow_signup: true, show_product_page: false })
    await w.get('[data-testid=sw-signup]').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('system.save_system_settings', { settings: { allow_signup: true } })
    expect(w.get('[data-testid=sw-signup]').attributes('aria-checked')).toBe('true')
    expect(w.get('[data-testid=switch-saved]').text()).toBe('Saved')
    post.mockResolvedValueOnce({ ...SYSTEM, allow_signup: true, show_product_page: true })
    await w.get('[data-testid=sw-product]').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('system.save_system_settings', { settings: { show_product_page: true } })
    expect(w.get('[data-testid=sw-product]').attributes('aria-checked')).toBe('true')
    // the form above keeps what was typed: a switch never refills it
    expect((w.get('[data-testid=f-turnstile-site]').element as HTMLInputElement).value).toBe('0x4FAKE')
  })
})
