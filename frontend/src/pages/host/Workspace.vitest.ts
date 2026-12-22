// @vitest-environment jsdom
// Settings > Workspace, the Product page panel: what "Book a demo" opens and why it is hidden, in the order the page
// checks it; None; what a save sends; a refused event type by its field, with the focus on it.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const { get, setDoc, session, ApiError } = vi.hoisted(() => ({
  get: vi.fn(),
  setDoc: vi.fn(),
  session: { demoAllowed: false, systemManager: true },
  ApiError: class extends Error {
    data: Record<string, any>
    constructor(data: Record<string, any>) {
      super('refused')
      this.data = data
    }
  },
}))
let settings: Record<string, any> = {}
vi.mock('@/api', () => ({ api: { get: (...args: any[]) => get(...args) }, ApiError, schedFetcher: vi.fn() }))
vi.mock('@/stores/session', () => ({ session, isSystemManager: () => session.systemManager }))
vi.mock('frappe-ui', () => ({
  createResource: () => ({ submit: async () => ({ has_permission: false }) }),
  createDocumentResource: () => {
    const resource: any = {
      doc: null,
      reload: async () => (resource.doc = { ...settings }),
      setValue: {
        submit: async (values: Record<string, any>) => {
          await setDoc(values)
          return (resource.doc = { ...resource.doc, ...values })
        },
      },
    }
    return resource
  },
}))
import Workspace from './Workspace.vue'

const TOUR = { name: 'ET-1', title: 'Product tour', is_active: 1, owner_label: 'Alex Morgan' }
const CALL = { name: 'ET-2', title: 'Intro call', is_active: 1, owner_label: 'Sam Rivera' }
const OLD = { name: 'ET-3', title: 'Old call', is_active: 0, owner_label: 'Sam Rivera' }
const LINK = { page_on: true, state: 'working', title: 'Product tour', owner: 'Alex Morgan', path: '/book/h/alex/tour', next_owner: null }
const SAM = { display_name: 'Sam Rivera', has_hours: false, gets_hours: true }

function answer(link: Record<string, any> | Error = {}, eventTypes = [TOUR, CALL, OLD]) {
  get.mockImplementation((name: string) => {
    if (name === 'host.list_event_types') return Promise.resolve(eventTypes)
    return link instanceof Error ? Promise.reject(link) : Promise.resolve({ ...LINK, ...link })
  })
}

async function show() {
  const wrapper = mount(Workspace, { attachTo: document.body, global: { stubs: { RouterLink: { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' } } } })
  await flushPromises()
  return wrapper
}
type Wrapper = Awaited<ReturnType<typeof show>>
const note = (wrapper: Wrapper) => wrapper.get('[data-testid=demo-link-note]').text()
const picker = (wrapper: Wrapper) => wrapper.findAllComponents({ name: 'UiCombobox' }).find((field) => field.props('id') === 'demo-event-type')!
async function pick(wrapper: Wrapper, value: string) {
  picker(wrapper).vm.$emit('update:modelValue', value)
  await flushPromises()
}
async function save(wrapper: Wrapper) {
  await wrapper.get('[data-testid=workspace-form]').trigger('submit')
  await flushPromises()
}

describe('Settings > Workspace: Product page', () => {
  beforeEach(() => {
    document.body.innerHTML = ''
    get.mockReset()
    setDoc.mockReset()
    session.systemManager = true
    settings = { demo_event_type: 'ET-1', demo_link_created: 1, landing_show_software: 1, default_timezone: 'UTC' }
  })

  it.each([
    ['working', {}, 'Visitors book "Product tour" with Alex Morgan.'],
    ['off', { state: 'off' }, 'This event type is off, so the button is hidden. Turn it on or choose another.'],
    ['owner off', { state: 'owner_off' }, 'Alex Morgan is not taking bookings, so the button is hidden. Choose another event type.'],
    ['no hours', { state: 'no_hours' }, 'Alex Morgan has no weekly hours, so the button is hidden. Add hours or choose another event type.'],
    ['none', { state: 'none' }, 'The product page shows no "Book a demo" button.'],
    ['waiting, its host has left and nobody can replace them', { page_on: false, state: 'pending' }, 'No one can take bookings yet. Invite a host and the "Book a demo" link is created for them.'],
    ['waiting', { page_on: false, state: 'pending', next_owner: SAM }, 'Ready. It turns on when the product page is turned on.'],
    ['waiting, host with an empty schedule', { page_on: false, state: 'pending', next_owner: { ...SAM, gets_hours: false } }, 'Sam Rivera has no weekly hours, so the page will have no button. They add hours under Availability, or you choose another event type.'],
    ['waiting, page on, with hours', { state: 'pending', next_owner: { ...SAM, has_hours: true } }, 'This event type is off, so the button is hidden. Turn it on, and visitors can book Alex Morgan. Their name, photo and free times become public.'],
    ['waiting, page on, no hours', { state: 'pending', next_owner: SAM }, 'The button is hidden. Alex Morgan adds weekly hours under Availability, then you turn this event type on.'],
    ['no record, page off, someone found', { page_on: false, state: 'missing', next_owner: SAM }, 'The link is created when the product page is turned on.'],
    ['no record, page off, nobody found', { page_on: false, state: 'missing' }, 'No one can take bookings yet. Invite a host and the "Book a demo" link is created for them.'],
    ['no record, page on', { state: 'missing' }, 'No one takes bookings yet. Make yourself a host in Settings or invite someone, and the link is created.'],
    ['chosen, page off', { page_on: false }, 'The product page is off. Visitors will book "Product tour" with Alex Morgan when it is on.'],
  ])('says what the button does: %s', async (_case, link, text) => {
    answer(link)
    const wrapper = await show()
    expect(note(wrapper)).toContain(text)
    expect(wrapper.find('[data-testid=demo-link-open]').exists()).toBe(_case === 'working')
    expect(wrapper.find('[data-testid=demo-link-edit]').exists()).toBe(_case === 'off' || _case.startsWith('waiting, page on'))
  })

  it('offers active event types, the current one when it is off, and None', async () => {
    settings.demo_event_type = 'ET-3'
    answer({ state: 'off' })
    const wrapper = await show()
    const labels = picker(wrapper).props('options').map((option: { label: string }) => option.label)
    expect(labels).toEqual(['None (hide the buttons)', 'Product tour · Alex Morgan', 'Intro call · Sam Rivera', 'Old call · Sam Rivera (off)'])
    expect(get).toHaveBeenCalledWith('host.list_event_types', { scope: 'all' })
  })

  it('a status that did not load comes first and leaves the form usable; then an unsaved choice', async () => {
    answer(new Error('offline'))
    let wrapper = await show()
    expect(note(wrapper)).toBe('The link status did not load. Reload the page to try again.')
    expect(wrapper.find('[data-testid=save-workspace]').exists()).toBe(true)
    wrapper.unmount()
    answer({ state: 'off' })
    wrapper = await show()
    await pick(wrapper, 'ET-2')
    expect(note(wrapper)).toBe('Save to use this event type.')
    await pick(wrapper, 'none')
    expect(note(wrapper)).toBe('Save to hide the buttons.')
  })

  it('saves None as empty, with the texts, and reads the status again', async () => {
    answer()
    const wrapper = await show()
    await pick(wrapper, 'none')
    await wrapper.get('[data-testid=f-landing-headline]').setValue(' Book time with Acme ')
    await wrapper.get('[data-testid=f-landing-show-software]').trigger('click')
    answer({ state: 'none' })
    await save(wrapper)
    expect(setDoc).toHaveBeenCalledWith(
      expect.objectContaining({ demo_event_type: '', landing_headline: 'Book time with Acme', landing_intro: '', landing_button_label: '', landing_show_software: 0 }),
    )
    expect(wrapper.find('[data-testid=workspace-saved]').exists()).toBe(true)
    expect(note(wrapper)).toBe('The product page shows no "Book a demo" button.')
  })

  it('while no link was made, shows that instead of None, and None is a choice that is sent', async () => {
    settings = { ...settings, demo_event_type: '', demo_link_created: 0 }
    answer({ page_on: false, state: 'missing', next_owner: SAM })
    const wrapper = await show()
    const labels = () => picker(wrapper).props('options').map((option: { label: string }) => option.label)
    expect((wrapper.get('[data-testid=f-demo-event-type]').element as HTMLInputElement).value).toBe('Not made yet')
    expect(labels().slice(0, 2)).toEqual(['Not made yet', 'None (hide the buttons)'])
    await save(wrapper)
    expect(setDoc.mock.calls[0][0]).not.toHaveProperty('demo_event_type')
    expect(setDoc.mock.calls[0][0]).not.toHaveProperty('demo_link_created')
    await pick(wrapper, 'none')
    expect(note(wrapper)).toBe('Save to hide the buttons.')
    answer({ page_on: false, state: 'none' })
    await save(wrapper)
    expect(setDoc).toHaveBeenLastCalledWith(expect.objectContaining({ demo_event_type: '', demo_link_created: 1 }))
    expect(labels()[0]).toBe('None (hide the buttons)')
  })

  it('reads the event types again after a save', async () => {
    answer()
    const wrapper = await show()
    answer({}, [TOUR, { ...CALL, is_active: 0 }])
    await save(wrapper)
    const labels = picker(wrapper).props('options').map((option: { label: string }) => option.label)
    expect(labels).toEqual(['None (hide the buttons)', 'Product tour · Alex Morgan'])
    expect(wrapper.find('[data-testid=workspace-saved]').exists()).toBe(true)
  })

  it('leaves the event type out of a save that did not change it', async () => {
    answer()
    const wrapper = await show()
    await wrapper.get('[data-testid=f-landing-button-label]').setValue('Talk to us')
    await save(wrapper)
    expect(setDoc.mock.calls[0][0]).not.toHaveProperty('demo_event_type')
    expect(setDoc.mock.calls[0][0].landing_button_label).toBe('Talk to us')
  })

  it('shows a refused event type by its field, focuses it, and clears the error on a new choice', async () => {
    answer()
    const wrapper = await show()
    await pick(wrapper, 'ET-2')
    setDoc.mockRejectedValueOnce(new ApiError({ fields: { demo_event_type: 'This event type is off. Turn it on or choose another.' } }))
    await save(wrapper)
    const input = wrapper.get('[data-testid=f-demo-event-type]').element
    const error = wrapper.get('[data-testid=f-demo-event-type-error]')
    expect(error.text()).toContain('This event type is off. Turn it on or choose another.')
    expect(input.getAttribute('aria-describedby')).toContain(error.element.id || error.element.closest('[id]')!.id)
    expect(document.activeElement).toBe(input)
    await pick(wrapper, 'ET-1')
    expect(wrapper.find('[data-testid=f-demo-event-type-error]').exists()).toBe(false)
  })

  it('while the page is off, a System Manager gets the way to turn it on and others learn who can', async () => {
    answer({ page_on: false })
    let wrapper = await show()
    expect(wrapper.get('[data-testid=product-page-off] a').attributes('data-to')).toBe('{"query":{"settings":"system"}}')
    wrapper.unmount()
    session.systemManager = false
    wrapper = await show()
    expect(wrapper.get('[data-testid=product-page-off]').text()).toBe('A System Manager can turn it on in Settings > System.')
  })
})
