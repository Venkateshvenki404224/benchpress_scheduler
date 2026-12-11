// @vitest-environment jsdom
// R-07, R-08: a host whose sign-in is off is marked; switching off a host with bookings to come asks first and says
// those bookings stay.
// T-29 (ux spec 44 sections 3.6, 6.8, 9 row 6): the admin note, the invite dialog, the invited state from
// admin.list_invite_states, Resend with the server's sentence, and the five states plus ready.
// Markup-only edits to the three tests above: none (the switch-off dialog is now a UiAlertDialog with the same test ids).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
const success = vi.fn()
const warning = vi.fn()
const loadSetup = vi.fn()
vi.mock('@/stores/setup', () => ({ loadSetup: (...a: any[]) => loadSetup(...a) }))
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: (...a: any[]) => post(...a) }, ApiError: class extends Error {} }))
vi.mock('@/lib/toast', () => ({ toast: { success: (...a: any[]) => success(...a), error: vi.fn(), warning: (...a: any[]) => warning(...a) } }))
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

// T-29 below: list_hosts and list_invite_states answered by method name.
const invite = (over: Record<string, unknown>) => ({ name: 'H1', signed_in: 1, invited_at: null, can_resend: 0, ...over })
const fail = (status: number, code: string | null = null, message = '') => Object.assign(new Error(message || 'x'), { status, code, data: {}, messages: message ? [message] : [] })
async function people(hosts: any, states: any[] = []) {
  get.mockImplementation((url: string) => {
    if (url === 'admin.list_hosts') return hosts instanceof Error ? Promise.reject(hosts) : Promise.resolve(hosts)
    if (url === 'admin.list_invite_states') return Promise.resolve(states)
    return Promise.resolve(null)
  })
  const w = mount(People, { attachTo: document.body, global: { stubs: { RouterLink: true } } })
  await flushPromises()
  return w
}
function type(testid: string, value: string) {
  const el = q(`[data-testid="${testid}"]`) as HTMLInputElement
  el.value = value
  el.dispatchEvent(new Event('input', { bubbles: true }))
}
async function submitInvite() {
  q('[data-testid=invite-form]')!.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
  await flushPromises()
}

describe('People (T-29)', () => {
  beforeEach(() => {
    get.mockReset()
    post.mockReset()
    success.mockReset()
    warning.mockReset()
    loadSetup.mockReset()
  })
  afterEach(() => document.body.replaceChildren())

  it('says under the title that the admin sets this up for the workspace (ADM-06)', async () => {
    await people([row({})])
    expect(q('[data-testid=people-note]')?.textContent).toContain('You set this up for the whole workspace.')
    expect(q('[data-testid=invite-open]')?.textContent).toContain('Invite host')
  })

  it('shows the invited state from list_invite_states, inside the person row', async () => {
    await people(
      [row({}), row({ name: 'H2', user: 'new@example.com', display_name: 'Demo Host Four' })],
      [invite({}), invite({ name: 'H2', signed_in: 0, invited_at: '2026-12-11 09:00:00', can_resend: 1 })],
    )
    expect(q('[data-testid="person-new@example.com"] [data-testid=invite-state-H2]')?.textContent).toContain('Invited, not signed in yet')
    expect(q('[data-testid=invite-state-H1]')).toBeNull()
    expect(q('[data-testid=invite-resend-H1]')).toBeNull()
    expect(q('[data-testid=invite-resend-H2]')?.getAttribute('aria-label')).toBe('Resend the invite to Demo Host Four')
  })

  it('hides Resend when can_resend is 0', async () => {
    await people([row({ name: 'H2' })], [invite({ name: 'H2', signed_in: 0, invited_at: '2026-12-11 09:00:00', can_resend: 0 })])
    expect(q('[data-testid=invite-state-H2]')).not.toBeNull()
    expect(q('[data-testid=invite-resend-H2]')).toBeNull()
  })

  it('Resend calls admin.resend_invite and says the email is queued again', async () => {
    await people([row({ name: 'H2' })], [invite({ name: 'H2', signed_in: 0, invited_at: '2026-12-11 09:00:00', can_resend: 1 })])
    post.mockResolvedValue({ name: 'H2', welcome_mail_queued: true })
    q('[data-testid=invite-resend-H2]')!.click()
    await flushPromises()
    expect(post).toHaveBeenCalledWith('admin.resend_invite', { name: 'H2' })
    expect(q('[data-testid=invite-resent-H2]')?.textContent).toBe('Invite email queued again.')
    expect(q('[data-testid=invite-resent-H2]')?.getAttribute('role')).toBe('status')
    expect(success).not.toHaveBeenCalled()
  })

  it.each([
    ['RATE_LIMITED', 429, 'This invite was sent again too many times in the last 24 hours. Try again tomorrow.'],
    ['NOT_CONFIGURED', 409, 'Outgoing email is not set up yet, so the invite was not sent. A System Manager adds the email account.'],
  ])('Resend shows the server sentence on %s', async (code, status, message) => {
    await people([row({ name: 'H2' })], [invite({ name: 'H2', signed_in: 0, invited_at: '2026-12-11 09:00:00', can_resend: 1 })])
    post.mockRejectedValue(fail(status, code, message))
    q('[data-testid=invite-resend-H2]')!.click()
    await flushPromises()
    const line = q('[data-testid=invite-resend-error-H2]')
    expect(line?.textContent).toBe(message)
    expect(line?.getAttribute('role')).toBe('alert')
  })

  it('invite dialog: Full name then Email; an empty submit sends nothing and says what to fix', async () => {
    await people([row({})])
    q('[data-testid=invite-open]')!.click()
    await flushPromises()
    const inputs = [...document.body.querySelectorAll('[data-testid=invite-dialog] input')].map((i) => i.getAttribute('data-testid'))
    expect(inputs.indexOf('invite-name')).toBeLessThan(inputs.indexOf('invite-email'))
    await submitInvite()
    expect(post).not.toHaveBeenCalled()
    expect(q('[data-testid=invite-name-error]')?.textContent).toContain('Enter their full name.')
    expect(q('[data-testid=invite-email-error]')?.textContent).toContain('Enter an email address like name@example.com.')
    expect(q('[data-testid=invite-name]')?.getAttribute('aria-describedby')).toBeTruthy()
  })

  it('invite: the server refusal shows by its field and typed values stay', async () => {
    await people([row({})])
    q('[data-testid=invite-open]')!.click()
    await flushPromises()
    type('invite-name', 'Demo Host Four')
    type('invite-email', 'demo.host4@example.com')
    await flushPromises()
    post.mockRejectedValue(Object.assign(fail(417, 'INVALID', 'Check the fields.'), { data: { fields: { email: 'Enter a valid email address.' } } }))
    await submitInvite()
    expect(post).toHaveBeenCalledWith('admin.invite_host', expect.objectContaining({ email: 'demo.host4@example.com', full_name: 'Demo Host Four' }))
    expect(q('[data-testid=invite-email-error]')?.textContent).toContain('Enter a valid email address.')
    expect((q('[data-testid=invite-name]') as HTMLInputElement).value).toBe('Demo Host Four')
    expect((q('[data-testid=invite-email]') as HTMLInputElement).value).toBe('demo.host4@example.com')
    expect(q('[data-testid=invite-dialog]')).not.toBeNull()
  })

  it('after Invite the dialog closes and the new row reads Invited, not signed in yet, with no success toast', async () => {
    const hosts = [row({})]
    const states = [invite({})]
    await people(hosts, states)
    q('[data-testid=invite-open]')!.click()
    await flushPromises()
    type('invite-name', 'Demo Host Four')
    type('invite-email', 'demo.host4@example.com')
    await flushPromises()
    post.mockImplementation(() => {
      hosts.push(row({ name: 'H4', user: 'demo.host4@example.com', display_name: 'Demo Host Four' }))
      states.push(invite({ name: 'H4', signed_in: 0, invited_at: '2026-12-11 09:00:00', can_resend: 1 }))
      return Promise.resolve({ name: 'H4', welcome_mail_queued: true })
    })
    await submitInvite()
    expect(q('[data-testid=invite-dialog]')).toBeNull()
    expect(q('[data-testid="person-demo.host4@example.com"] [data-testid=invite-state-H4]')?.textContent).toContain('Invited, not signed in yet')
    expect(success).not.toHaveBeenCalled()
    expect(warning).not.toHaveBeenCalled()
    expect(loadSetup).toHaveBeenCalled()
  })

  it('invites several people at once: "Name <email>" or an email alone, commas or lines; bad lines stay (owner, 12 Dec 2026)', async () => {
    await people([row({})])
    q('[data-testid=invite-open]')!.click()
    await flushPromises()
    const toggle = q('[data-testid=invite-mode]') as HTMLButtonElement
    toggle.click()
    await flushPromises()
    const box = q('[data-testid=invite-many] textarea, textarea[data-testid=invite-many]') as HTMLTextAreaElement
    box.value = 'Priya Nair <priya@example.com>, tom.becker@example.com\nnot-an-email'
    box.dispatchEvent(new Event('input', { bubbles: true }))
    await flushPromises()
    expect(q('[data-testid=invite-send]')!.textContent).toContain('Send 2 invites')
    post.mockResolvedValue({ name: 'H', welcome_mail_queued: true })
    await submitInvite()
    const invites = post.mock.calls.filter((c) => c[0] === 'admin.invite_host').map((c) => [c[1].full_name, c[1].email])
    expect(invites).toEqual([
      ['Priya Nair', 'priya@example.com'],
      ['Tom Becker', 'tom.becker@example.com'],
    ])
    expect(q('[data-testid=invite-many-result]')!.textContent).toContain('not-an-email')
    expect((q('[data-testid=invite-many] textarea, textarea[data-testid=invite-many]') as HTMLTextAreaElement).value).toBe('not-an-email')
  })

  it('warns when no set-password email went out', async () => {
    await people([row({})])
    q('[data-testid=invite-open]')!.click()
    await flushPromises()
    type('invite-name', 'Demo Host Four')
    type('invite-email', 'demo.host4@example.com')
    await flushPromises()
    post.mockResolvedValue({ name: 'H4', welcome_mail_queued: false })
    await submitInvite()
    expect(warning.mock.calls[0][0]).toBe('Invited, but no set-password email was sent because outgoing email is not set up yet.')
  })

  it('switch-off asks through an alert dialog with the safe button "Keep on"; a refusal stays in the dialog', async () => {
    await people([row({ upcoming: 1 })])
    q('[data-testid="active-one@example.com"]')!.click()
    await flushPromises()
    const dlg = q('[data-testid=switch-off-dialog]')
    expect(dlg?.getAttribute('role')).toBe('alertdialog')
    expect(q('[data-testid=switch-off-keep]')?.textContent).toContain('Keep on')
    post.mockRejectedValue(fail(500, null, 'Server is busy.'))
    q('[data-testid=switch-off-confirm]')!.click()
    await flushPromises()
    expect(q('[data-testid=switch-off-error]')?.textContent).toContain('Not saved.')
    expect(q('[data-testid=switch-off-dialog]')).not.toBeNull()
  })

  it('five states plus ready', async () => {
    await people([])
    expect(q('[data-testid=people-state]')?.getAttribute('data-state')).toBe('empty')
    expect(q('[data-testid=people-empty]')?.textContent).toContain('No hosts yet')
    document.body.replaceChildren()

    await people(fail(500, null, ''))
    expect(q('[data-testid=people-state]')?.getAttribute('data-state')).toBe('error')
    expect(q('[data-testid=people-state]')?.textContent).toContain('People did not load')
    document.body.replaceChildren()

    await people(fail(403))
    expect(q('[data-testid=people-state]')?.getAttribute('data-state')).toBe('forbidden')
    expect(q('[data-testid=people-state]')?.textContent).toContain('You cannot see this')
    document.body.replaceChildren()

    await people(fail(0))
    expect(q('[data-testid=people-state]')?.getAttribute('data-state')).toBe('offline')
    expect(q('[data-testid=people-state]')?.textContent).toContain('You are offline')
    document.body.replaceChildren()

    await people([row({})])
    expect(q('[data-testid=people-state]')?.getAttribute('data-state')).toBe('ready')
    expect(q('[data-testid=people-list]')).not.toBeNull()
    document.body.replaceChildren()

    get.mockImplementation(() => new Promise(() => {}))
    mount(People, { attachTo: document.body })
    await flushPromises()
    expect(q('[data-testid=people-state]')?.getAttribute('data-state')).toBe('loading')
    expect(q('[data-testid=people-state]')?.getAttribute('aria-busy')).toBe('true')
  })
})
