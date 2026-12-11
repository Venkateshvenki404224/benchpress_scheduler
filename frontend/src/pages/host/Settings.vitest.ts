// @vitest-environment jsdom
// Settings for an admin without a host profile: their own account (name, photo, time zone; owner, 12 Dec 2026) and a
// short line about taking bookings with Make me a host (never for the built-in Administrator).
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: (...a: any[]) => post(...a) }, ApiError: class {} }))
const session = vi.hoisted(() => ({ user: 'Administrator', fullName: 'Administrator', host: null as any, isAdmin: true }))
vi.mock('@/stores/session', () => ({ session, isAdmin: () => session.isAdmin }))
import Settings from './Settings.vue'

async function show() {
  const w = mount(Settings, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}

describe('Settings without a host profile', () => {
  beforeEach(() => {
    get.mockReset()
    post.mockReset()
    Object.assign(session, { user: 'Administrator', fullName: 'Administrator', host: null, isAdmin: true })
  })

  it('Administrator: their own account form, a line with Open People, no Make me a host, no host profile call', async () => {
    const account = { email: 'admin@example.com', first_name: 'Administrator', last_name: '', full_name: 'Administrator', user_image: '', time_zone: 'Asia/Kolkata' }
    get.mockImplementation((url: string) => Promise.resolve(url === 'account.get_account' ? account : {}))
    post.mockResolvedValue({ ...account, first_name: 'Site', last_name: 'Admin', full_name: 'Site Admin' })
    const w = await show()
    expect(w.find('[data-testid=account-form]').exists()).toBe(true)
    expect(w.get('[data-testid=account-email]').text()).toBe('admin@example.com')
    expect(w.get('[data-testid=settings-no-host]').text()).toContain('You do not take bookings with this account')
    expect(w.find('[data-testid=settings-no-host-people]').exists()).toBe(true)
    expect(w.find('[data-testid=make-me-host]').exists()).toBe(false)
    expect(get).toHaveBeenCalledWith('account.get_account')
    expect(get).not.toHaveBeenCalledWith('host.get_profile')
    await w.get('form[data-testid=account-form], [data-testid=account-form] form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('account.save_account', { account: { first_name: 'Administrator', last_name: '', user_image: '', time_zone: 'Asia/Kolkata' } })
    expect(session.fullName).toBe('Site Admin')
  })

  it('a workspace admin can make themselves a host', async () => {
    Object.assign(session, { user: 'owner@example.com', fullName: 'Owner' })
    get.mockResolvedValue({ email: 'owner@example.com', first_name: 'Owner', last_name: '', full_name: 'Owner', user_image: '', time_zone: 'UTC' })
    post.mockResolvedValue({})
    const reload = vi.fn()
    vi.stubGlobal('location', { ...window.location, reload })
    const w = await show()
    await w.get('[data-testid=make-me-host] button, button[data-testid=make-me-host]').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('admin.make_me_host', {})
    expect(reload).toHaveBeenCalled()
    vi.unstubAllGlobals()
  })

  it('a host gets the profile form as before', async () => {
    Object.assign(session, { user: 'host@example.com', host: { slug: 'h' }, isAdmin: false })
    get.mockImplementation((url: string) =>
      Promise.resolve(url === 'host.get_profile' ? { display_name: 'Host', slug: 'h', timezone: 'UTC', time_format: '24 h' } : { cards: [], mail: null }),
    )
    const w = await show()
    expect(w.find('[data-testid=settings-no-host]').exists()).toBe(false)
    expect(get).toHaveBeenCalledWith('host.get_profile')
  })
})
