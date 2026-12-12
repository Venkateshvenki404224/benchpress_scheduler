// @vitest-environment jsdom
// SEC-12: the sign-in failure toast is a fixed text; nothing from the address bar reaches it.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const error = vi.fn()
const replace = vi.fn()
const query: Record<string, string> = {}
vi.mock('@/lib/toast', () => ({ toast: { error: (...a: any[]) => error(...a), success: vi.fn() } }))
vi.mock('@/api', () => ({
  api: { get: vi.fn(() => Promise.resolve({ cards: [], mail: { state: 'not_connected' } })), post: vi.fn(() => Promise.resolve({})) },
  ApiError: class extends Error {},
}))
vi.mock('@/stores/session', () => ({ isAdmin: () => false, isSystemManager: () => false, session: { host: null, roles: [] } }))
vi.mock('vue-router', async (orig) => ({
  ...((await orig()) as object),
  useRoute: () => ({ path: '/integrations', query }),
  useRouter: () => ({ replace }),
}))
import Integrations from './Integrations.vue'

const mountPage = async () => {
  const w = mount(Integrations, { global: { stubs: { RouterLink: true } } })
  await flushPromises()
  return w
}

describe('Integrations sign-in result', () => {
  beforeEach(() => {
    error.mockReset()
    replace.mockReset()
    for (const k of Object.keys(query)) delete query[k]
  })

  it('never shows the reason from the address', async () => {
    Object.assign(query, { oauth: 'error', reason: 'Your session expired, call +1 555 0100' })
    await mountPage()
    expect(error).not.toHaveBeenCalled()
    Object.assign(query, { oauth: 'failed', reason: 'Your session expired, call +1 555 0100' })
    await mountPage()
    expect(error).toHaveBeenCalledTimes(1)
    expect(error).toHaveBeenCalledWith('The sign-in did not finish.')
    expect(JSON.stringify(error.mock.calls)).not.toContain('555')
    expect(replace).toHaveBeenCalledWith({ path: '/integrations', query: {} })
  })
})
