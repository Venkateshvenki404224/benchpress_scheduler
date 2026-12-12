// @vitest-environment jsdom
// T-31: the booking page's parts on the kit. Slots are UiButtons that act at once and say which one is chosen
// (aria-pressed); the form fills from a prefilled link, ties each message to its field, keeps the input, and its
// Confirm shows it is working and cannot be pressed twice; the confirmation names the time, the zone, the join link
// and Add to calendar, with no dash in the time range.
import { describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { nextTick, reactive } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import SlotList from '@/components/guest/SlotList.vue'
import BookingForm from '@/components/guest/BookingForm.vue'
import Confirmation from '@/components/guest/Confirmation.vue'

vi.mock('@/lib/parent', () => ({ postToParent: vi.fn(() => true) }))

async function withRouter() {
  const r = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<div />' } }, { path: '/r', component: { template: '<div />' } }] })
  r.push('/')
  await r.isReady()
  return r
}

function fakeStore(over: Record<string, unknown> = {}) {
  return reactive({
    start: '2030-01-10T10:00:00Z',
    tz: 'Asia/Kolkata',
    hour12: false,
    name: 'Asha Demo',
    email: 'asha.demo@example.com',
    answers: {} as Record<string, unknown>,
    consent: false,
    website: '',
    captcha: '',
    captchaRound: 0,
    submitting: false,
    fieldErrors: {} as Record<string, string>,
    formError: '' as string,
    event: { title: 'Intro call', duration_minutes: 30, questions: [] as any[] },
    slotLabel: (iso: string) => new Intl.DateTimeFormat('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'Asia/Kolkata' }).format(new Date(iso)),
    ...over,
  }) as any
}

describe('slot buttons', () => {
  it('are kit buttons with aria-pressed and act on the first tap', async () => {
    const w = mount(SlotList, {
      props: {
        date: '2030-01-10',
        slots: [{ start: '2030-01-10T09:00:00Z' }, { start: '2030-01-10T10:00:00Z', seats_left: 3 }],
        tz: 'UTC',
        hour12: false,
        selected: '2030-01-10T10:00:00Z',
        label: (iso: string) => iso.slice(11, 16),
      },
      slots: { zone: '<p data-testid="zone-line">UTC (UTC)</p>' },
    })
    const btns = w.findAll('[data-testid=slot]')
    expect(btns).toHaveLength(2)
    expect(btns.map((b) => b.element.tagName)).toEqual(['BUTTON', 'BUTTON'])
    expect(btns.map((b) => b.attributes('aria-pressed'))).toEqual(['false', 'true'])
    expect(btns[1].attributes('data-variant')).toBe('primary')
    expect(btns[0].attributes('data-variant')).toBe('secondary')
    expect(btns[1].text()).toContain('3 seats left')
    // the zone sits right under the heading, before the times
    const html = w.html()
    expect(html.indexOf('zone-line')).toBeGreaterThan(html.indexOf('slot-heading'))
    expect(html.indexOf('zone-line')).toBeLessThan(html.indexOf('data-testid="slot"'))
    await btns[0].trigger('click')
    expect(w.emitted('pick')).toEqual([['2030-01-10T09:00:00Z']])
  })
})

describe('booking form', () => {
  it('a prefilled link leaves nothing to type; the chosen time names the zone, with no dash', async () => {
    const s = fakeStore()
    const w = mount(BookingForm, { props: { store: s }, attachTo: document.body })
    await flushPromises()
    expect((w.get('[data-testid=bf-name]').element as HTMLInputElement).value).toBe('Asha Demo')
    expect((w.get('[data-testid=bf-email]').element as HTMLInputElement).value).toBe('asha.demo@example.com')
    const when = w.get('[data-testid=form-when]').text()
    expect(when).toContain('15:30 to 16:00')
    expect(when).toContain('Asia/Kolkata')
    expect(when).not.toMatch(/[–—]/)
    // the form's heading takes the focus, not an input (no phone keyboard over Confirm)
    expect(document.activeElement).toBe(w.get('[data-testid=form-heading]').element)
    w.unmount()
  })

  it('Confirm shows it is working and cannot be pressed twice', async () => {
    const s = fakeStore({ submitting: true })
    const w = mount(BookingForm, { props: { store: s } })
    const b = w.get('[data-testid=bf-submit]')
    expect(b.attributes('type')).toBe('submit')
    expect(b.attributes('aria-busy')).toBe('true')
    expect(b.attributes('disabled')).toBeDefined()
    await w.get('form').trigger('submit')
    expect(w.emitted('submit')).toBeUndefined()
    w.unmount()
  })

  it('messages are tied to their fields and the typed text stays', async () => {
    const s = fakeStore({ name: '', email: 'asha@', fieldErrors: { name: 'Enter your name.', email: 'Enter an email address like name@example.com.' } })
    const w = mount(BookingForm, { props: { store: s }, attachTo: document.body })
    await flushPromises()
    const email = w.get('[data-testid=bf-email]')
    expect(email.attributes('aria-invalid')).toBe('true')
    const ids = (email.attributes('aria-describedby') || '').split(/\s+/)
    const err = w.get('[data-testid=bf-email-error]')
    expect(ids).toContain(err.attributes('id'))
    expect(err.text()).toContain('Enter an email address like name@example.com.')
    expect((email.element as HTMLInputElement).value).toBe('asha@')
    expect(w.get('[data-testid=bf-name-error]').text()).toContain('Enter your name.')
    // fixing the field takes its message away at once
    s.email = 'asha@example.com'
    await nextTick()
    await nextTick()
    expect(s.fieldErrors.email).toBeUndefined()
    w.unmount()
  })

  it('offline and failed sends say what happened in our words', async () => {
    const s = fakeStore({ formError: 'offline' })
    const w = mount(BookingForm, { props: { store: s } })
    expect(w.get('[data-testid=bf-error]').text()).toContain('You are offline. Your answers are kept. Confirm again when you are back online.')
    s.formError = 'error'
    await nextTick()
    expect(w.get('[data-testid=bf-error]').text()).toContain('Your booking was not sent.')
    expect(w.get('[data-testid=bf-error]').text()).not.toMatch(/please|invalid|sorry/i)
    w.unmount()
  })
})

describe('confirmation', () => {
  it('shows the time with its zone, the join link and Add to calendar', async () => {
    const r = await withRouter()
    const w = mount(Confirmation, {
      props: {
        booking: {
          uid: 'bk_1',
          status: 'Confirmed',
          event_title: 'Intro call',
          start: '2030-01-10T10:00:00Z',
          end: '2030-01-10T10:30:00Z',
          duration_minutes: 30,
          invitee_tz: 'Asia/Kolkata',
          hosts: [{ display_name: 'Demo Host One' }],
          location_type: 'Jitsi',
          join_url: 'https://meet.example.com/bp-demo',
        },
        tz: 'Asia/Kolkata',
        hour12: false,
        email: 'asha.demo@example.com',
        ics: 'BEGIN:VCALENDAR',
        manageToken: 'tok',
      },
      global: { plugins: [r] },
    })
    expect(w.get('[data-testid=conf-heading]').text()).toBe('You are booked')
    const when = w.get('[data-testid=conf-when]').text()
    expect(when).toContain('15:30 to 16:00')
    expect(when).toContain('Asia/Kolkata (GMT+5:30)')
    expect(when).not.toMatch(/[–—]/)
    const join = w.get('[data-testid=conf-join]')
    expect(join.element.tagName).toBe('A')
    expect(join.attributes('href')).toBe('https://meet.example.com/bp-demo')
    expect(join.attributes('data-variant')).toBe('primary')
    expect(w.find('[data-testid=conf-calendar]').exists()).toBe(true)
    expect(w.get('[data-testid=conf-ics]').element.tagName).toBe('BUTTON')
    expect(w.get('[data-testid=conf-google]').attributes('target')).toBe('_blank')
    expect(w.get('[data-testid=conf-links]').text()).toMatch(/^Need to change it\? Reschedule or cancel the booking\.$/)
    expect(w.get('[data-testid=conf-reschedule]').attributes('href')).toBe('/r#tok')
  })
})
