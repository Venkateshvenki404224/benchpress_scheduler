// @vitest-environment jsdom
// R-07, R-08: a host whose sign-in is off is marked; switching off a host with bookings to come asks first and says
// those bookings stay.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
const success = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: (...a: any[]) => post(...a) }, ApiError: class extends Error {} }))
vi.mock('@/lib/toast', () => ({ toast: { success: (...a: any[]) => success(...a), error: vi.fn(), warning: vi.fn() } }))
import People from './People.vue'

const row = (over: Record<string, unknown>) => ({ name: 'H1', user: 'one@example.com', display_name: 'Demo Host One', slug: 'one', timezone: 'UTC', is_active: 1, user_enabled: 1, upcoming: 0, teams: [], ...over })
const q = (sel: string) => document.body.querySelector(sel) as HTMLElement | null

async function page(rows: any[]) {
  get.mockResolvedValue(rows)
  const w = mount(People, { attachTo: document.body })
  await flushPromises()
  return w
}

describe('People', () => {
  beforeEach(() => {
    get.mockReset()
    success.mockReset()
    post.mockReset().mockImplementation((_u: string, b: any) => Promise.resolve({ ...row({}), is_active: b.active ? 1 : 0, upcoming: 2 }))
  })
  afterEach(() => document.body.replaceChildren())

  it('marks a host whose sign-in is off', async () => {
    await page([row({ user: 'gone@example.com', user_enabled: 0 }), row({ name: 'H2', user: 'here@example.com' })])
    expect(q('[data-testid="signin-off-gone@example.com"]')?.textContent).toContain('Sign-in off')
    expect(q('[data-testid="signin-off-here@example.com"]')).toBeNull()
  })

  it('asks before switching off a host with upcoming bookings, and says they stay', async () => {
    await page([row({ upcoming: 2 })])
    q('[data-testid="active-one@example.com"]')!.click()
    await flushPromises()
    expect(post).not.toHaveBeenCalled()
    expect(q('[data-testid=switch-off-upcoming]')?.textContent).toContain('Their 2 upcoming bookings stay: invitees can still reschedule or cancel them.')
    q('[data-testid=switch-off-confirm]')!.click()
    await flushPromises()
    expect(post).toHaveBeenCalledWith('admin.set_host_active', { name: 'H1', active: false })
    expect(success.mock.calls[0][0]).toContain('Demo Host One is off.')
    expect(success.mock.calls[0][0]).toContain('2 upcoming bookings stay')
  })

  it('switches off at once when nothing is booked', async () => {
    post.mockResolvedValue({ ...row({}), is_active: 0, upcoming: 0 })
    await page([row({})])
    q('[data-testid="active-one@example.com"]')!.click()
    await flushPromises()
    expect(q('[data-testid=switch-off-dialog]')).toBeNull()
    expect(post).toHaveBeenCalledWith('admin.set_host_active', { name: 'H1', active: false })
  })
})
