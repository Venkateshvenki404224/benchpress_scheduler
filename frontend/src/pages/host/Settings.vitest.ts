// @vitest-environment jsdom
// Settings for an admin without a host profile: a note instead of the server's error, and Make me a host (never for
// the built-in Administrator).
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

  it('Administrator: a note with Open People, no Make me a host, and no call for a profile', async () => {
    const w = await show()
    expect(w.get('[data-testid=settings-no-host]').text()).toContain('Administrator has no host profile')
    expect(w.find('[data-testid=settings-no-host-people]').exists()).toBe(true)
    expect(w.find('[data-testid=make-me-host]').exists()).toBe(false)
    expect(get).not.toHaveBeenCalled()
  })

  it('a workspace admin can make themselves a host', async () => {
    Object.assign(session, { user: 'owner@example.com', fullName: 'Owner' })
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
