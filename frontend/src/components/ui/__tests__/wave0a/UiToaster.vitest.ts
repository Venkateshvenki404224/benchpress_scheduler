// @vitest-environment jsdom
// Settles two points 31 section 2.5.4 left UNVERIFIED: Reka keeps toasts added before the provider mounts, and
// duration Infinity keeps a toast open.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { defineComponent } from 'vue'
import UiProvider from '../../UiProvider.vue'
import UiToaster from '../../UiToaster.vue'
import { TOAST_DURATION } from '../../toastManager'
import { toast } from '@/lib/toast'
import { q, tick, until } from './helpers'

const App = defineComponent({ components: { UiProvider, UiToaster }, template: '<UiProvider><UiToaster /><p>page</p></UiProvider>' })
const toastEl = (status: string) => q(`[data-toast-status="${status}"]`)
const all = () => Array.from(document.body.querySelectorAll<HTMLElement>('[data-toast-status]'))

let w: VueWrapper | null = null
afterEach(async () => {
  vi.useRealTimers()
  toast.dismiss()
  await tick(30)
  w?.unmount()
  w = null
})

describe('UiToaster and lib/toast', () => {
  it('shows a toast added before the provider mounted', async () => {
    toast.success('Saved before mount')
    w = mount(App, { attachTo: document.body })
    const el = await until(() => toastEl('success'))
    expect(el.textContent).toContain('Saved before mount')
  })

  it('error and warning are foreground (assertive), success and info background (polite); data-toast-status on each', async () => {
    w = mount(App, { attachTo: document.body })
    toast.error('Could not save')
    toast.warning('Calendar keys missing')
    toast.success('Saved')
    toast.info('Copied')
    await until(() => all().length === 4)
    await until(() => document.body.querySelectorAll('[role=alert]').length >= 3)
    const announcer = (text: string) =>
      Array.from(document.body.querySelectorAll<HTMLElement>('[role=alert]')).find((n) => n.textContent!.includes(text))!
    // At most 3 show at once; the oldest (the error, added first) waits as data-limited.
    expect(toastEl('success')!.textContent).toContain('Saved')
    expect(toastEl('info')!.textContent).toContain('Copied')
    expect(toastEl('warning')!.textContent).toContain('Calendar keys missing')
    expect(announcer('Calendar keys missing').getAttribute('aria-live')).toBe('assertive')
    expect(announcer('Saved').getAttribute('aria-live')).toBe('polite')
    expect(announcer('Copied').getAttribute('aria-live')).toBe('polite')
    expect(toastEl('error')!.hasAttribute('data-limited')).toBe(true)
    // the status is in words too, never colour alone
    expect(toastEl('warning')!.textContent).toContain('Warning')
  })

  it('an error has no timer (duration Infinity) while success closes after 5 s', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] })
    w = mount(App, { attachTo: document.body })
    toast.error('Payment provider is down')
    toast.success('Saved')
    for (let i = 0; i < 5 && !(toastEl('error') && toastEl('success')); i++) await vi.advanceTimersByTimeAsync(20)
    expect(toastEl('error')).not.toBeNull()
    expect(toastEl('success')).not.toBeNull()
    await vi.advanceTimersByTimeAsync(TOAST_DURATION + 500)
    expect(toastEl('success')).toBeNull()
    await vi.advanceTimersByTimeAsync(10 * 60 * 1000)
    expect(toastEl('error')).not.toBeNull()
    expect(toastEl('error')!.getAttribute('data-state')).toBe('open')
    const announcer = Array.from(document.body.querySelectorAll<HTMLElement>('[role=alert]')).find((n) => n.textContent!.includes('Payment provider'))
    expect(announcer!.getAttribute('aria-live')).toBe('assertive')
  })

  it('the same message twice shows once; the close button closes it', async () => {
    w = mount(App, { attachTo: document.body })
    toast.error('Not allowed')
    toast.error('Not allowed')
    const el = await until(() => toastEl('error'))
    await tick()
    expect(all().length).toBe(1)
    ;(el.querySelector('button[aria-label=Close]') as HTMLElement).click()
    await until(() => !toastEl('error'))
  })
})
