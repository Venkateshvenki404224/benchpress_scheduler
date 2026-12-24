// @vitest-environment jsdom
// Settings for an admin without a host profile: their own account (name, photo, time zone; owner, 12 Dec 2026) and a
// short line about taking bookings with Make me a host (never for the built-in Administrator). The language is on the
// person's User (issue #27): sent only when changed, and the page reloads only after it was saved.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const get = vi.fn()
const post = vi.fn()
vi.mock('@/api', () => ({ api: { get: (...a: any[]) => get(...a), post: (...a: any[]) => post(...a) }, ApiError: class {} }))
// frappe.client through frappe-ui: reads go to `get`, writes to `post`, with the method's dotted name
vi.mock('frappe-ui', () => ({
  createResource: (options: { url: string }) => ({
    fetch: (params: unknown) => get(options.url, params),
    submit: (params: unknown) => post(options.url, params),
  }),
}))
const session = vi.hoisted(() => ({ user: 'Administrator', fullName: 'Administrator', host: null as any, isAdmin: true }))
vi.mock('@/stores/session', () => ({ session, isAdmin: () => session.isAdmin }))
import Settings from './Settings.vue'
import LanguageSelect from '@/components/host/LanguageSelect.vue'
import { UiSelect } from '@/components/ui'

const LANGUAGES = [
  { language_code: 'en', language_name: 'English' },
  { language_code: 'de', language_name: 'Deutsch' },
]
const HOST_ROW = { name: 'HOST-1', display_name: 'Host', slug: 'host-one', timezone: 'UTC', time_format: '24 h' }
const reload = vi.fn()
/** Answers each read by its method and doctype. */
function serve({ account = {} as object, userRead = () => Promise.resolve({ language: 'en' }) as Promise<unknown> } = {}) {
  get.mockImplementation((url: string, params: any) => {
    if (url === 'frappe.translate.get_all_languages') return Promise.resolve(LANGUAGES)
    if (url !== 'frappe.client.get_value') return Promise.resolve({ cards: [], mail: null })
    if (params.doctype === 'Scheduler Host') return Promise.resolve(HOST_ROW)
    return Array.isArray(params.fieldname) && params.fieldname.length === 1 ? userRead() : Promise.resolve(account)
  })
}
const sent = () => post.mock.calls.map(([, params]) => params as any)
async function submit(w: Awaited<ReturnType<typeof show>>, testid = 'settings-form') {
  await w.get(`form[data-testid=${testid}], [data-testid=${testid}] form`).trigger('submit')
  await flushPromises()
}
async function pickLanguage(w: Awaited<ReturnType<typeof show>>, code: string) {
  w.getComponent(LanguageSelect).getComponent(UiSelect).vm.$emit('update:modelValue', code)
  await flushPromises()
}
const languageShown = (w: Awaited<ReturnType<typeof show>>) => w.get('[data-testid=f-language]').text()

async function show() {
  const w = mount(Settings, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}

describe('Settings without a host profile', () => {
  beforeEach(() => {
    get.mockReset()
    post.mockReset()
    reload.mockReset()
    vi.stubGlobal('location', { ...window.location, reload })
    Object.assign(session, { user: 'Administrator', fullName: 'Administrator', host: null, isAdmin: true })
  })
  afterEach(() => vi.unstubAllGlobals())

  it('Administrator: their own account form, a line with Open People, no Make me a host, no host profile call', async () => {
    const account = { email: 'admin@example.com', first_name: 'Administrator', last_name: '', full_name: 'Administrator', user_image: '', time_zone: 'Asia/Kolkata', language: 'en' }
    serve({ account })
    post.mockResolvedValue({ ...account, first_name: 'Site', last_name: 'Admin', full_name: 'Site Admin' })
    const w = await show()
    expect(w.find('[data-testid=account-form]').exists()).toBe(true)
    expect(w.get('[data-testid=account-email]').text()).toBe('admin@example.com')
    expect(w.get('[data-testid=settings-no-host]').text()).toContain('You do not take bookings with this account')
    expect(w.find('[data-testid=settings-no-host-people]').exists()).toBe(true)
    expect(w.find('[data-testid=make-me-host]').exists()).toBe(false)
    expect(get).toHaveBeenCalledWith('frappe.client.get_value', { doctype: 'User', filters: { name: 'Administrator' }, fieldname: ['email', 'full_name', 'first_name', 'last_name', 'user_image', 'time_zone', 'language'] })
    expect(get.mock.calls.some(([, params]) => (params as any)?.doctype === 'Scheduler Host')).toBe(false)
    await w.get('form[data-testid=account-form], [data-testid=account-form] form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('frappe.client.set_value', {
      doctype: 'User',
      name: 'Administrator',
      fieldname: { first_name: 'Administrator', last_name: '', user_image: '', time_zone: 'Asia/Kolkata' },
    })
    expect(session.fullName).toBe('Site Admin')
    expect(reload).not.toHaveBeenCalled()
  })

  it('AccountForm: a changed language goes in the same save and the page reloads once', async () => {
    const account = { email: 'admin@example.com', first_name: 'Administrator', last_name: '', full_name: 'Administrator', user_image: '', time_zone: 'UTC', language: 'en' }
    serve({ account })
    post.mockResolvedValue({ ...account, language: 'de' })
    const w = await show()
    await pickLanguage(w, 'de')
    expect(w.find('[data-testid=account-unsaved]').exists()).toBe(true)
    await submit(w, 'account-form')
    expect(sent()).toEqual([
      { doctype: 'User', name: 'Administrator', fieldname: { first_name: 'Administrator', last_name: '', user_image: '', time_zone: 'UTC', language: 'de' } },
    ])
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('AccountForm: a failed save keeps the chosen language and does not reload', async () => {
    serve({ account: { email: 'admin@example.com', first_name: 'Administrator', time_zone: 'UTC', language: 'en' } })
    post.mockRejectedValue(new Error('The server is busy.'))
    const w = await show()
    await pickLanguage(w, 'de')
    await submit(w, 'account-form')
    expect(w.get('[data-testid=account-not-saved]').text()).toBe('Not saved. The server is busy.')
    expect(languageShown(w)).toContain('Deutsch')
    expect(reload).not.toHaveBeenCalled()
  })

  it('a workspace admin can make themselves a host', async () => {
    Object.assign(session, { user: 'owner@example.com', fullName: 'Owner' })
    get.mockResolvedValue({ email: 'owner@example.com', first_name: 'Owner', last_name: '', full_name: 'Owner', user_image: '', time_zone: 'UTC' })
    post.mockResolvedValue({})
    const w = await show()
    await w.get('[data-testid=make-me-host] button, button[data-testid=make-me-host]').trigger('click')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('admin.make_me_host', {})
    expect(reload).toHaveBeenCalled()
  })

  it('a host gets the profile form as before', async () => {
    Object.assign(session, { user: 'host@example.com', host: { name: 'HOST-1', slug: 'h' }, isAdmin: false })
    serve()
    post.mockImplementation((_url: string, params: any) => Promise.resolve({ ...params.fieldname, time_format: '24 h' }))
    const w = await show()
    expect(w.find('[data-testid=settings-no-host]').exists()).toBe(false)
    expect(get).toHaveBeenCalledWith('frappe.client.get_value', {
      doctype: 'Scheduler Host',
      filters: { name: 'HOST-1' },  // by name from the boot data: a host may not filter hosts by `user`
      fieldname: ['name', 'display_name', 'slug', 'photo', 'bio', 'timezone', 'time_format'],
    })
    // the profile is saved on the host's own row, never who they are or whether they take bookings
    await w.vm.$nextTick()
    await (w.vm as any).$.setupState.save()
    await flushPromises()
    expect(post).toHaveBeenCalledTimes(1) // the unchanged language is not sent
    expect(reload).not.toHaveBeenCalled()
    const [url, params] = post.mock.calls[0]
    expect(url).toBe('frappe.client.set_value')
    expect(params.doctype).toBe('Scheduler Host')
    expect(params.name).toBe('HOST-1')
    expect(Object.keys(params.fieldname).sort()).toEqual(['bio', 'display_name', 'photo', 'slug', 'time_format', 'timezone'])
  })
})

describe('Settings: a host and their language', () => {
  beforeEach(() => {
    get.mockReset()
    post.mockReset()
    reload.mockReset()
    vi.stubGlobal('location', { ...window.location, reload })
    Object.assign(session, { user: 'host@example.com', fullName: 'Host', host: { name: 'HOST-1', slug: 'host-one' }, isAdmin: false })
    serve()
    post.mockImplementation((_url: string, params: any) => Promise.resolve({ ...params.fieldname }))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('saves the profile, then the changed language on their User, and reloads once', async () => {
    const w = await show()
    expect(get).toHaveBeenCalledWith('frappe.client.get_value', { doctype: 'User', filters: { name: 'host@example.com' }, fieldname: ['language'] })
    expect(languageShown(w)).toContain('English')
    await pickLanguage(w, 'de')
    expect(w.find('[data-testid=settings-unsaved]').exists()).toBe(true)
    await submit(w)
    expect(sent().map((p) => p.doctype)).toEqual(['Scheduler Host', 'User'])
    expect(sent()[0].fieldname).not.toHaveProperty('language')
    expect(sent()[1]).toEqual({ doctype: 'User', name: 'host@example.com', fieldname: { language: 'de' } })
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('sends no language when the profile is not saved', async () => {
    post.mockRejectedValue(new Error('The server is busy.'))
    const w = await show()
    await pickLanguage(w, 'de')
    await submit(w)
    expect(sent().map((p) => p.doctype)).toEqual(['Scheduler Host'])
    expect(w.get('[data-testid=settings-not-saved]').text()).toContain('The server is busy.')
    expect(languageShown(w)).toContain('Deutsch')
    expect(reload).not.toHaveBeenCalled()
  })

  it('says the language was not saved, keeps the choice and sends it again on the next save', async () => {
    post.mockImplementation((_url: string, params: any) =>
      params.doctype === 'User' ? Promise.reject(new Error('The server is busy.')) : Promise.resolve({ ...params.fieldname }),
    )
    const w = await show()
    await pickLanguage(w, 'de')
    await submit(w)
    expect(w.get('[data-testid=settings-not-saved]').text()).toBe('Profile saved. Language not saved. The server is busy.')
    expect(w.find('[data-testid=settings-saved]').exists()).toBe(false)
    expect(languageShown(w)).toContain('Deutsch')
    expect(reload).not.toHaveBeenCalled()

    post.mockReset()
    post.mockImplementation((_url: string, params: any) => Promise.resolve({ ...params.fieldname }))
    await submit(w)
    expect(sent().at(-1).fieldname).toEqual({ language: 'de' })
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('works with the language field off when the language could not be read', async () => {
    serve({ userRead: () => Promise.reject(new Error('nope')) })
    const w = await show()
    expect(w.get('[data-testid=f-language]').attributes()).toHaveProperty('disabled')
    expect(languageShown(w)).toBe('') // not "Site language": it is not known
    expect(w.text()).toContain('Your language did not load. Reload the page to try again.')
    await submit(w)
    expect(sent().map((p) => p.doctype)).toEqual(['Scheduler Host'])
    expect(w.find('[data-testid=settings-saved]').exists()).toBe(true)
    expect(reload).not.toHaveBeenCalled()
  })
})
