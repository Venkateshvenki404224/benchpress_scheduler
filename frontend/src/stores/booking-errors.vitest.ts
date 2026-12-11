// @vitest-environment jsdom
// T-31: every message on the booking form is our own (ux spec 44 §4.3): never the server's sentence, never
// "please" or "invalid"; offline sends nothing and keeps the answers; a slot taken keeps the answers and the next
// times of the day are there to pick.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

let postImpl: (body: any) => Promise<any> = async () => ({})
let slots = [{ start: '2030-01-10T09:00:00Z' }, { start: '2030-01-10T10:00:00Z' }, { start: '2030-01-10T11:00:00Z' }]
const posted: any[] = []

class FakeApiError extends Error {
  status: number
  code: string
  data: any
  messages: string[]
  constructor(status: number, code: string, data: any = {}, messages: string[] = []) {
    super(messages[0] || code)
    this.status = status
    this.code = code
    this.data = data
    this.messages = messages
  }
}

vi.mock('@/api', () => ({
  ApiError: class extends Error {},
  api: {
    get: vi.fn(async (name: string) => {
      if (name === 'public.get_public_page')
        return {
          host: { display_name: 'Demo Host One' },
          event: {
            title: 'Intro call',
            duration_minutes: 30,
            first_month: '2030-01',
            last_month: '2030-03',
            questions: [
              { key: 'company', label: 'Company', type: 'short text', required: 1, options: [] },
              { key: 'terms', label: 'I read the agenda', type: 'checkbox', required: 1, options: [] },
            ],
          },
        }
      return { slots }
    }),
    post: vi.fn(async (_n: string, body: any) => {
      posted.push(body)
      return postImpl(body)
    }),
  },
}))
import { createBookingStore } from './booking'

const NO_FILLER = /\b(please|invalid|oops|sorry)\b/i

async function ready() {
  const s = createBookingStore('h/demo-host1/intro-call', '?name=Asha%20Demo&email=asha.demo%40example.com')
  s.tz = 'UTC'
  await s.init()
  s.pickSlot('2030-01-10T10:00:00Z')
  s.answers.company = 'Demo Co'
  s.answers.terms = 'Yes'
  return s
}

beforeEach(() => {
  posted.length = 0
  slots = [{ start: '2030-01-10T09:00:00Z' }, { start: '2030-01-10T10:00:00Z' }, { start: '2030-01-10T11:00:00Z' }]
  postImpl = async (body) => ({ booking: { uid: 'u1', start: body.start, status: 'Confirmed' }, manage_token: 't', ics: '', replayed: false })
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2030-01-05T10:00:00Z'))
})
afterEach(() => {
  vi.useRealTimers()
  Object.defineProperty(window.navigator, 'onLine', { configurable: true, get: () => true })
})

describe('booking form words (ux spec 44 §4.3)', () => {
  it('a prefilled link fills name and email, so Confirm is the only step left', async () => {
    const s = await ready()
    expect(s.name).toBe('Asha Demo')
    expect(s.email).toBe('asha.demo@example.com')
    expect(await s.submit('')).toBe(true)
    expect(posted).toHaveLength(1)
  })

  it('a second Confirm while the first is on its way sends nothing', async () => {
    const s = await ready()
    let release: (v: any) => void = () => {}
    postImpl = () => new Promise((r) => (release = r))
    const first = s.submit('')
    await Promise.resolve()
    expect(s.submitting).toBe(true)
    expect(await s.submit('')).toBe(false)
    release({ booking: { uid: 'u2', start: s.start, status: 'Confirmed' }, manage_token: 't', ics: '', replayed: false })
    expect(await first).toBe(true)
    expect(posted).toHaveLength(1)
  })

  it('empty fields get the spec words, with no filler word', async () => {
    const s = await ready()
    s.name = ''
    s.email = 'not an address'
    s.answers.company = ''
    s.answers.terms = 'No'
    expect(await s.submit('I agree to the terms.')).toBe(false)
    expect(s.fieldErrors).toEqual({
      name: 'Enter your name.',
      email: 'Enter an email address like name@example.com.',
      'q:company': 'Answer this question to book.',
      'q:terms': 'Tick this box to book.',
      consent: 'Tick the box to agree, then confirm.',
    })
    for (const m of Object.values(s.fieldErrors)) expect(m).not.toMatch(NO_FILLER)
    expect(posted).toHaveLength(0)
    // typed values are kept
    expect(s.answers.company).toBe('')
    expect(s.email).toBe('not an address')
  })

  it('INVALID from the server: our own words by field, never its sentence', async () => {
    const s = await ready()
    postImpl = async () => {
      throw new FakeApiError(417, 'INVALID', { fields: ['email', 'company'] }, ['Invalid email, please check'])
    }
    expect(await s.submit('')).toBe(false)
    expect(s.fieldErrors.email).toBe('Enter an email address like name@example.com.')
    expect(s.fieldErrors['q:company']).toBe('Check this answer and confirm again.')
    for (const m of Object.values(s.fieldErrors)) expect(m).not.toMatch(NO_FILLER)
    expect(s.answers.company).toBe('Demo Co')
  })

  it('offline: nothing is sent, the form says so, the answers stay', async () => {
    const s = await ready()
    Object.defineProperty(window.navigator, 'onLine', { configurable: true, get: () => false })
    expect(await s.submit('')).toBe(false)
    expect(s.formError).toBe('offline')
    expect(posted).toHaveLength(0)
    expect(s.name).toBe('Asha Demo')
  })

  it('a dropped answer and a rate limit are form errors, not field errors', async () => {
    const s = await ready()
    postImpl = async () => {
      throw new FakeApiError(502, '')
    }
    expect(await s.submit('')).toBe(false)
    expect(s.formError).toBe('error')
    postImpl = async () => {
      throw new FakeApiError(429, 'RATE_LIMITED')
    }
    expect(await s.submit('')).toBe(false)
    expect(s.formError).toBe('ratelimited')
    expect(s.fieldErrors).toEqual({})
  })

  it('slot taken: answers kept, the day stays chosen and its next times are there', async () => {
    const s = await ready()
    postImpl = async () => {
      slots = [{ start: '2030-01-10T09:00:00Z' }, { start: '2030-01-10T11:00:00Z' }]
      throw new FakeApiError(409, 'SLOT_TAKEN')
    }
    expect(await s.submit('')).toBe(false)
    expect(s.state).toBe('slottaken')
    expect(s.start).toBe('')
    expect(s.date).toBe('2030-01-10')
    expect(s.daySlots.map((x) => x.start)).toEqual(['2030-01-10T09:00:00Z', '2030-01-10T11:00:00Z'])
    expect(s.name).toBe('Asha Demo')
    expect(s.answers.company).toBe('Demo Co')
    s.pickSlot('2030-01-10T11:00:00Z')
    expect(s.state).toBe('ready')
    expect(s.step).toBe('form')
  })
})
