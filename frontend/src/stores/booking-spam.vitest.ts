// @vitest-environment jsdom
// SEC-04: the form sends the server's form stamp back, never sooner than min_fill_seconds after the page loaded,
// and with the bot check turned on it needs a Turnstile answer, sent once.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const posted: any[] = []
let event: Record<string, unknown> = {}
vi.mock('@/api', () => ({
  ApiError: class extends Error {},
  api: {
    get: vi.fn(async (name: string) => {
      if (name === 'public.get_public_page')
        return { host: { display_name: 'H' }, event: { title: 'T', duration_minutes: 30, first_month: '2030-01', last_month: '2030-03', questions: [], ...event } }
      return { slots: [{ start: '2030-01-10T10:00:00Z' }] }
    }),
    post: vi.fn(async (_n: string, body: any) => {
      posted.push({ ...body, at: Date.now() })
      return { booking: { uid: 'u', start: body.start }, manage_token: 't', ics: '', replayed: false }
    }),
  },
}))
import { createBookingStore } from './booking'

async function ready() {
  const s = createBookingStore('h/a/b', '')
  s.tz = 'UTC'
  await s.init()
  s.pickSlot('2030-01-10T10:00:00Z')
  s.name = 'Demo'
  s.email = 'demo@example.com'
  return s
}

describe('booking form spam checks', () => {
  beforeEach(() => {
    posted.length = 0
    vi.useFakeTimers({ toFake: ['setTimeout', 'Date'] })
  })
  afterEach(() => vi.useRealTimers())

  it('waits out the minimum fill time, then sends the stamp', async () => {
    event = { form_stamp: '1796000000.0123456789abcdef0123456789abcdef', min_fill_seconds: 2, captcha_site_key: '' }
    const s = await ready()
    const loaded = Date.now()
    const done = s.submit('')
    await vi.advanceTimersByTimeAsync(1000)
    expect(posted.length).toBe(0) // still inside the fill time
    await vi.advanceTimersByTimeAsync(1500)
    expect(await done).toBe(true)
    expect(posted.length).toBe(1)
    expect(posted[0].at - loaded).toBeGreaterThanOrEqual(2000)
    expect(posted[0].form_stamp).toBe('1796000000.0123456789abcdef0123456789abcdef')
    expect(posted[0].captcha).toBe('')
  })

  it('does not wait when the page was open long enough', async () => {
    event = { form_stamp: '1796000000.0123456789abcdef0123456789abcdef', min_fill_seconds: 2, captcha_site_key: '' }
    const s = await ready()
    await vi.advanceTimersByTimeAsync(5000)
    const done = s.submit('')
    await vi.advanceTimersByTimeAsync(0)
    expect(await done).toBe(true)
    expect(posted.length).toBe(1)
  })

  it('needs the Turnstile answer when the check is on, and sends it once', async () => {
    event = { form_stamp: '', min_fill_seconds: 2, captcha_site_key: '1x00000000000000000000AA' }
    const s = await ready()
    expect(await s.submit('')).toBe(false)
    expect(s.fieldErrors.captcha).toBe('Please complete the check, then confirm again.')
    expect(posted.length).toBe(0)
    s.captcha = 'XXXX.DUMMY.TOKEN.XXXX'
    const round = s.captchaRound
    expect(await s.submit('')).toBe(true)
    expect(posted[0].captcha).toBe('XXXX.DUMMY.TOKEN.XXXX')
    expect(s.captcha).toBe('')
    expect(s.captchaRound).toBe(round + 1)
  })
})
