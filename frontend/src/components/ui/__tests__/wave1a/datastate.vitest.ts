// @vitest-environment jsdom
// Kit wave 1a (plan 40 T-15): UiDataState takes state loading, empty, error, forbidden, offline or ready with a named
// slot for each, and stateOf(resource, isEmpty) maps an ApiError 403 to forbidden and status 0, 502, 503, 504 or the
// offline flag to offline (31 section 2.5.6). Without a slot a state shows the standard words of ux spec 44 6.0.
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { reactive, ref } from 'vue'
import { createMemoryHistory, createRouter } from 'vue-router'
import { ApiError } from '@/api'
import { connection } from '@/stores/ui'
import { boot } from '@/boot'
import { UiDataState, failureState, stateOf } from '../..'
import { tick } from '../wave0a/helpers'

const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: { template: '<p />' } }] })
let w: VueWrapper | undefined
afterEach(() => {
  w?.unmount()
  w = undefined
  connection.offline = false
  boot.kind = 'host'
})

const apiError = (status: number, body: Record<string, unknown> = {}) => new ApiError(status, body)

describe('stateOf', () => {
  it('maps a failed load: 403 forbidden; 0, 502, 503, 504 offline; a network TypeError offline; others error', () => {
    expect(stateOf({ error: apiError(403) })).toBe('forbidden')
    for (const s of [0, 502, 503, 504]) expect(stateOf({ error: apiError(s) }), String(s)).toBe('offline')
    expect(stateOf({ error: new TypeError('Failed to fetch') })).toBe('offline')
    for (const s of [400, 404, 417, 429, 500]) expect(stateOf({ error: apiError(s) }), String(s)).toBe('error')
    expect(failureState(apiError(500), true)).toBe('offline')
    expect(failureState(apiError(403), true)).toBe('forbidden')
  })

  it('uses the offline flag of stores/ui.ts', () => {
    connection.offline = true
    expect(stateOf({ error: apiError(500) })).toBe('offline')
    expect(stateOf({ loading: false })).toBe('offline')
    expect(stateOf({ loading: true })).toBe('loading')
    expect(stateOf({ data: [1] })).toBe('ready')
    expect(stateOf({ error: apiError(500) }, undefined, { offline: false })).toBe('error')
  })

  it('loading, empty and ready; data already shown stays when a reload fails; refs and isEmpty functions work', () => {
    expect(stateOf({ loading: true })).toBe('loading')
    expect(stateOf(null)).toBe('loading')
    expect(stateOf({ data: [] })).toBe('empty')
    expect(stateOf({ data: [{ a: 1 }] })).toBe('ready')
    expect(stateOf({ data: [{ a: 1 }], error: apiError(500) })).toBe('ready')
    expect(stateOf({ data: { rows: [] } }, (d) => !(d as { rows: unknown[] }).rows.length)).toBe('empty')
    expect(stateOf({ data: { rows: [] } }, false)).toBe('ready')
    expect(stateOf({ data: [1] }, true)).toBe('empty')
    const res = ref({ loading: false, data: null as unknown, error: apiError(403) as unknown })
    expect(stateOf(res)).toBe('forbidden')
    const live = reactive({ loading: false, data: [] as number[], error: null })
    expect(stateOf(live)).toBe('empty')
  })
})

describe('UiDataState', () => {
  const SLOTS = {
    loading: '<p data-s="loading">sk</p>',
    empty: '<p data-s="empty">none</p>',
    error: '<p data-s="error">err</p>',
    forbidden: '<p data-s="forbidden">no</p>',
    offline: '<p data-s="offline">off</p>',
    default: '<p data-s="ready">rows</p>',
  }
  it('renders the named slot of each state; data-state and testid on the root; aria-busy only while loading', async () => {
    w = mount(UiDataState, { props: { state: 'loading' }, slots: SLOTS, attrs: { 'data-testid': 'ds' } })
    for (const s of ['loading', 'empty', 'error', 'forbidden', 'offline', 'ready'] as const) {
      await w.setProps({ state: s })
      const root = w.get('[data-testid="ds"]')
      expect(root.attributes('data-state')).toBe(s)
      expect(root.findAll('[data-s]').map((e) => e.attributes('data-s'))).toEqual([s])
      expect(root.attributes('aria-busy')).toBe(s === 'loading' ? 'true' : undefined)
    }
  })

  it('without slots: loading says "Loading {0}" at once and shows the skeleton only after the delay', async () => {
    w = mount(UiDataState, { props: { state: 'loading', label: 'Bookings', delay: 50 }, slots: { default: 'rows' } })
    expect(w.text()).toBe('Loading Bookings')
    expect(w.find('[data-part="skeleton"]').exists()).toBe(false)
    await tick(90)
    const sk = w.get('[data-part="skeleton"]')
    expect(sk.attributes('aria-hidden')).toBe('true')
    await w.setProps({ state: 'ready' })
    expect(w.text()).toBe('rows')
  })

  it('without slots: error with the standard words, the server line and Try again only when @retry is set', async () => {
    let retried = 0
    w = mount(UiDataState, {
      props: { state: 'error', label: 'Bookings', error: apiError(417, { sched_error: { code: 'INVALID' }, _server_messages: JSON.stringify([JSON.stringify({ message: 'The calendar is not connected.' })]) }), onRetry: () => retried++ },
    })
    const block = w.get('[data-part="error"]')
    expect(block.attributes('role')).toBe('alert')
    expect(block.get('h2').text()).toBe('Bookings did not load')
    // 48 M10: an error is the server's failure; connection words belong to the offline state only.
    expect(block.text()).toContain('The server ran into a problem. Trying again may help.')
    expect(block.text()).not.toMatch(/connection/i)
    expect(block.text()).toContain('The calendar is not connected.')
    await w.get('[data-part="retry"]').trigger('click')
    expect(retried).toBe(1)
    w.unmount()
    w = mount(UiDataState, { props: { state: 'error', error: apiError(500, { message: 'Traceback (most recent call last)' }) } })
    expect(w.find('[data-part="retry"]').exists()).toBe(false)
    expect(w.text()).not.toContain('Traceback')
  })

  it('without slots: forbidden names no one and links to the Dashboard in the host app only; offline retries', async () => {
    w = mount(UiDataState, { props: { state: 'forbidden', forbiddenText: 'Your role cannot see reports. Ask a Scheduler admin in your workspace for access.' }, global: { plugins: [router] } })
    expect(w.get('h2').text()).toBe('You cannot see this')
    expect(w.text()).toContain('Your role cannot see reports.')
    expect(w.get('[data-part="home"]').attributes('href')).toBe('/')
    w.unmount()
    boot.kind = 'guest'
    w = mount(UiDataState, { props: { state: 'forbidden' } })
    expect(w.text()).toContain('Ask a Scheduler admin in your workspace for access.')
    expect(w.find('[data-part="home"]').exists()).toBe(false)
    w.unmount()
    let retried = 0
    w = mount(UiDataState, { props: { state: 'offline', onRetry: () => retried++ } })
    expect(w.get('h2').text()).toBe('You are offline')
    expect(w.text()).toContain('This page needs a connection to load. It loads when you are back online.')
    await w.get('[data-part="retry"]').trigger('click')
    expect(retried).toBe(1)
  })

  it('empty without its slot shows the default slot (the T-08 stub behaviour); the error slot gets error and retry', async () => {
    w = mount(UiDataState, { props: { state: 'empty' }, slots: { default: '<p data-s>list</p>' } })
    expect(w.find('[data-s]').exists()).toBe(true)
    w.unmount()
    const err = apiError(500)
    let retried = 0
    w = mount(UiDataState, {
      props: { state: 'error', error: err, onRetry: () => retried++ },
      slots: { error: `<template #error="{ error, retry }"><button data-r @click="retry">{{ error.status }}</button></template>` },
    })
    expect(w.get('[data-r]').text()).toBe('500')
    await w.get('[data-r]').trigger('click')
    expect(retried).toBe(1)
  })
})
