// @vitest-environment jsdom
// R-05, R-06, R-14: the admin health panel on Integrations says what is broken in plain words.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a) } }))
import HealthPanel from '../HealthPanel.vue'

const good = {
  email_ready: true,
  scheduler_enabled: true,
  mail_failed_7d: 0,
  mail_waiting: 0,
  calendars_to_reconnect: [],
  queued_jobs: 0,
  failed_jobs_24h: 0,
  demo_mode: false,
}
const show = async (health: Record<string, unknown>) => {
  get.mockResolvedValue({ ...good, ...health })
  const w = mount(HealthPanel, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}
const ok = (w: Awaited<ReturnType<typeof show>>, key: string) => w.get(`[data-testid=health-${key}]`).attributes('data-ok')

describe('Health panel', () => {
  beforeEach(() => get.mockReset())

  it('all good', async () => {
    const w = await show({})
    expect(get).toHaveBeenCalledWith('admin.get_health')
    expect(w.get('[data-testid=health-summary]').text()).toBe('All good')
    expect(['email', 'scheduler', 'mail', 'calendars'].map((k) => ok(w, k))).toEqual(['1', '1', '1', '1'])
  })

  it('names each problem and what to do', async () => {
    const w = await show({
      email_ready: false,
      scheduler_enabled: false,
      mail_failed_7d: 2,
      calendars_to_reconnect: [{ display_name: 'Demo Host One', provider: 'Google' }],
    })
    expect(w.get('[data-testid=health-summary]').text()).toBe('4 problems')
    expect(w.get('[data-testid=health-email]').text()).toContain('Email is not set up')
    expect(w.get('[data-testid=health-scheduler]').text()).toContain('Background jobs are off')
    expect(w.get('[data-testid=health-mail]').text()).toContain('2 booking emails were not delivered in the last 7 days')
    expect(w.find('[data-testid=health-open-log]').exists()).toBe(true)
    expect(w.get('[data-testid=health-calendars]').text()).toContain('Demo Host One (Google)')
  })

  it('mail waiting for more than an hour is a problem; a demo site counts as email set up', async () => {
    const w = await show({ email_ready: false, demo_mode: true, mail_waiting: 1 })
    expect(ok(w, 'email')).toBe('1')
    expect(w.get('[data-testid=health-mail]').text()).toContain('1 booking email has waited more than an hour')
    expect(w.find('[data-testid=health-open-log]').exists()).toBe(false)
  })
})
