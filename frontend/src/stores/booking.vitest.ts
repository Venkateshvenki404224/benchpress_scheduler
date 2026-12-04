// @vitest-environment jsdom
import { describe, expect, it, vi, beforeEach } from 'vitest'

const calls: string[] = []
vi.mock('@/api', () => ({
  ApiError: class extends Error {},
  api: {
    get: vi.fn(async (name: string, args: any) => {
      calls.push(name + ':' + (args.month || ''))
      if (name === 'public.get_public_page')
        return { host: { display_name: 'H' }, event: { title: 'T', duration_minutes: 30, questions: [], first_month: '2030-01', last_month: '2030-03' } }
      return { slots: [{ start: '2030-01-10T22:00:00Z' }, { start: '2030-01-11T09:00:00Z' }] }
    }),
    post: vi.fn(),
  },
}))
import { createBookingStore, addMonth, lastDayOf } from './booking'

beforeEach(() => (calls.length = 0))

describe('booking store', () => {
  it('preselects the first free day and calls get_slots once per month', async () => {
    const s = createBookingStore('h/a/b', '')
    s.tz = 'UTC'
    await s.init()
    expect(s.date).toBe('2030-01-10')
    await s.loadMonth('2030-01-01'.slice(0, 7))
    expect(calls.filter((c) => c.startsWith('public.get_slots'))).toHaveLength(1)
  })
  it('a zone change makes no call and moves a slot to another date', async () => {
    const s = createBookingStore('h/a/b', '')
    s.tz = 'UTC'
    await s.init()
    const n = calls.length
    s.pickSlot('2030-01-10T22:00:00Z')
    s.setZone('Asia/Kolkata')
    expect(s.date).toBe('2030-01-11')
    s.setHour12(false)
    expect(calls.length).toBe(n)
  })
  it('month helpers', () => {
    expect(addMonth('2030-12', 1)).toBe('2031-01')
    expect(lastDayOf('2030-02')).toBe('2030-02-28')
  })
})
