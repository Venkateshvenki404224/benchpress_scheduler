import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, schedFetcher } from './api'
import { __ } from './i18n'

function stubFetch(status: number, body: unknown) {
  const f = vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } }))
  vi.stubGlobal('window', { fetch: f, csrf_token: undefined })
  return f
}

afterEach(() => vi.unstubAllGlobals())

describe('schedFetcher', () => {
  it('keeps the error body as ApiError {status, code, data} and sends no CSRF header without a token', async () => {
    const f = stubFetch(409, { sched_error: { code: 'SLOT_TAKEN', data: { slots: ['x'] } }, exc_type: 'ValidationError' })
    const err: any = await schedFetcher({ url: 'public.create_booking', method: 'POST', params: { a: 1 } }).catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect([err.status, err.code, err.data]).toEqual([409, 'SLOT_TAKEN', { slots: ['x'] }])
    const [url, init] = f.mock.calls[0] as any
    expect(url).toBe('/api/method/benchpress_scheduler.api.public.create_booking')
    expect(init.headers['X-Frappe-CSRF-Token']).toBeUndefined()
    expect(init.body).toBe('{"a":1}')
  })
  it('sends the CSRF header only when window.csrf_token exists, and GET params go in the query', async () => {
    const f = stubFetch(200, { message: { ok: true } })
    ;(window as any).csrf_token = 'T'
    expect(await schedFetcher({ url: 'host.list_bookings', method: 'GET', params: { tab: 'past', n: null } })).toEqual({ ok: true })
    const [url, init] = f.mock.calls[0] as any
    expect(url).toBe('/api/method/benchpress_scheduler.api.host.list_bookings?tab=past')
    expect(init.headers['X-Frappe-CSRF-Token']).toBe('T')
    expect(init.body).toBeUndefined()
  })
})

describe('__', () => {
  it('returns the text and fills {0} placeholders', () => {
    vi.stubGlobal('window', { __messages: { Save: 'Enregistrer' } })
    expect(__('Save')).toBe('Enregistrer')
    expect(__('Hi {0}, {1}', ['a', 2])).toBe('Hi a, 2')
  })
  it('prefers the entry of the context, and falls back to the plain entry', () => {
    vi.stubGlobal('window', { __messages: { Book: 'Buch', 'Book:verb': 'Buchen' } })
    expect(__('Book', null, 'verb')).toBe('Buchen')
    expect(__('Book', [], 'noun')).toBe('Buch')
    expect(__('Book')).toBe('Buch')
    expect(__('Cancel', null, 'verb')).toBe('Cancel')
  })
  it('shows the text itself when a translation is empty', () => {
    vi.stubGlobal('window', { __messages: { Save: '', Book: 'Buch', 'Book:verb': '' } })
    expect(__('Save')).toBe('Save')
    expect(__('Book', null, 'verb')).toBe('Buch')
  })
  it('fills the placeholders of the translated text, in its own order', () => {
    vi.stubGlobal('window', { __messages: { '{0} with {1}': '{1}: {0}', 'Hi {0}:greeting': 'Salut {0}' } })
    expect(__('{0} with {1}', ['Call', 'Ada'])).toBe('Ada: Call')
    expect(__('Hi {0}', ['Ada'], 'greeting')).toBe('Salut Ada')
  })
  it('never reads a key inherited from Object', () => {
    vi.stubGlobal('window', { __messages: {} })
    expect(__('constructor')).toBe('constructor')
  })
})
