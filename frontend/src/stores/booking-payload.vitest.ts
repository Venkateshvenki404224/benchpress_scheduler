// @vitest-environment jsdom
// V-02: a checkbox-list answer goes to the server as a list, a single checkbox as a boolean, text as text.
// V-10: ?preview=1 reaches get_public_page and get_slots.
import { describe, expect, it, vi } from 'vitest'

const getCalls: { name: string; args: any }[] = []
const posted: any[] = []
vi.mock('@/api', () => ({
  ApiError: class extends Error {},
  api: {
    get: vi.fn(async (name: string, args: any) => {
      getCalls.push({ name, args })
      if (name === 'public.get_public_page')
        return {
          host: { display_name: 'H' },
          event: {
            title: 'T',
            duration_minutes: 30,
            first_month: '2030-01',
            last_month: '2030-03',
            questions: [
              { key: 'topics', label: 'Topics', type: 'checkboxes', required: 1, options: ['Sales', 'Support'] },
              { key: 'news', label: 'News', type: 'checkbox', required: 0, options: [] },
              { key: 'note', label: 'Note', type: 'short text', required: 0, options: [] },
            ],
          },
        }
      return { slots: [{ start: '2030-01-10T10:00:00Z' }] }
    }),
    post: vi.fn(async (_n: string, body: any) => {
      posted.push(body)
      return { booking: { uid: 'u', start: body.start }, manage_token: 't', ics: '', replayed: false }
    }),
  },
}))
import { createBookingStore } from './booking'

describe('booking answers payload', () => {
  it('sends the ticked options as a list and a checkbox as a boolean', async () => {
    const s = createBookingStore('h/a/b', '')
    s.tz = 'UTC'
    await s.init()
    s.pickSlot('2030-01-10T10:00:00Z')
    s.name = 'Demo'
    s.email = 'demo@example.com'
    expect(await s.submit('')).toBe(false) // required list is empty
    expect(s.fieldErrors['q:topics']).toBeTruthy()
    s.answers.topics = ['Sales', 'Support']
    s.answers.news = 'No'
    s.answers.note = ' hi '
    expect(await s.submit('')).toBe(true)
    expect(posted[0].answers).toEqual({ topics: ['Sales', 'Support'], news: false, note: 'hi' })
  })
  it('passes preview=1 to the page and the slots', async () => {
    getCalls.length = 0
    const s = createBookingStore('h/a/b', '?preview=1')
    await s.init()
    expect(getCalls.find((c) => c.name === 'public.get_public_page')!.args.preview).toBe(1)
    expect(getCalls.find((c) => c.name === 'public.get_slots')!.args.preview).toBe(1)
    getCalls.length = 0
    await createBookingStore('h/a/b', '').init()
    expect(getCalls.find((c) => c.name === 'public.get_slots')!.args.preview).toBeUndefined()
  })
})
