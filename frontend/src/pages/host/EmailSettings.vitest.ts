// @vitest-environment jsdom
// Settings > Email (owner, 12 Dec 2026: no Desk). Benchpress staff set up the outgoing account here; a Scheduler admin
// sees the state and what to ask for. The password is never filled in from the server.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: (...a: any[]) => post(...a) }, ApiError: class {} }))
const session = vi.hoisted(() => ({ user: 'staff@example.com' }))
vi.mock('@/stores/session', () => ({ session }))
import EmailSettings from './EmailSettings.vue'

const READY = {
  state: 'ready',
  editable: true,
  can_edit: true,
  mail_waiting: 0,
  mail_failed_7d: 0,
  account: {
    sender_name: 'Example Bookings',
    email_id: 'bookings@example.com',
    smtp_server: 'smtp.office365.com',
    smtp_port: 587,
    security: 'starttls',
    login_id: '',
    no_auth: false,
    has_password: true,
  },
}

async function show(answer: unknown) {
  get.mockResolvedValue(answer)
  const w = mount(EmailSettings, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}

describe('Settings > Email', () => {
  beforeEach(() => {
    get.mockReset()
    post.mockReset()
  })

  it('not set up, staff: Google is picked and fills the server; the help links to app passwords', async () => {
    const w = await show({ state: 'not_set_up', editable: false, can_edit: true, account: null, mail_waiting: 3, mail_failed_7d: 0 })
    expect(w.get('[data-testid=email-status]').attributes('data-ready')).toBe('0')
    expect(w.get('[data-testid=email-waiting]').text()).toContain('3 emails are waiting')
    expect((w.get('[data-testid=email-server]').element as HTMLInputElement).value).toBe('smtp.gmail.com')
    expect(w.get('[data-testid=email-provider-help]').html()).toContain('https://support.google.com/accounts/answer/185833')
    expect(w.find('[data-testid=email-test]').exists()).toBe(false)
  })

  it('ready: the saved server shows, the password stays empty, Save sends the form and a test can be sent', async () => {
    const w = await show(READY)
    expect(w.get('[data-testid=email-status]').text()).toContain('Mail goes out from Example Bookings <bookings@example.com>')
    expect((w.get('[data-testid=email-server]').element as HTMLInputElement).value).toBe('smtp.office365.com')
    expect((w.get('[data-testid=email-password]').element as HTMLInputElement).value).toBe('')
    expect(w.text()).toContain('A password is saved')
    post.mockResolvedValueOnce(READY)
    await w.get('[data-testid=email-form]').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('integrations.save_outgoing_email', {
      account: expect.objectContaining({ email_id: 'bookings@example.com', smtp_server: 'smtp.office365.com', smtp_port: 587, security: 'starttls', password: '' }),
    })
    expect(w.get('[data-testid=email-saved]').text()).toContain('accepted the sign-in')
    post.mockResolvedValueOnce({ ok: true, to: 'staff@example.com' })
    await w.get('[data-testid=email-test] form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenLastCalledWith('integrations.send_test_email', { to: 'staff@example.com' })
    expect(w.get('[data-testid=email-test-result]').text()).toContain('Sent to staff@example.com')
  })

  it('a Scheduler admin: no form and no test, only the state and what to ask for', async () => {
    const w = await show({ state: 'not_set_up', editable: false, can_edit: false, account: null, mail_waiting: 0, mail_failed_7d: 0 })
    expect(w.find('[data-testid=email-form]').exists()).toBe(false)
    expect(w.find('[data-testid=email-test]').exists()).toBe(false)
    expect(w.get('[data-testid=email-ask]').text()).toContain('Benchpress support sets up the sending account')
  })
})
