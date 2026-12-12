// @vitest-environment jsdom
// UiFileField (plan 40 T-13, RK-09b): a UiButton opens a hidden native file input; Enter and Space open it once;
// the BrandForm / ProfileForm accept list, 2 MB limit and message are the default; the chosen File is emitted.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import src from '../../UiFileField.vue?raw'
import UiFileField, { accepts, DEFAULT_ACCEPT, DEFAULT_MAX_BYTES } from '../../UiFileField.vue'

const MESSAGE = 'Choose a PNG, JPG or GIF image under 2 MB.'
const keydown = (el: Element, k: string) => el.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true }))
const keyup = (el: Element, k: string) => el.dispatchEvent(new KeyboardEvent('keyup', { key: k, bubbles: true, cancelable: true }))

function mountField(props: Record<string, unknown> = {}) {
  return mount(UiFileField, {
    attachTo: document.body,
    props: { label: 'Upload', fileLabel: 'Logo file', inputTestid: 'file-logo', ...props },
    attrs: { 'data-testid': 'choose-logo' },
  })
}
function choose(input: HTMLInputElement, file: File) {
  Object.defineProperty(input, 'files', { value: [file], configurable: true })
  input.dispatchEvent(new Event('change', { bubbles: true }))
}

afterEach(() => vi.restoreAllMocks())

describe('UiFileField', () => {
  it('has the Reka and APG lines in its header and is no longer a stub', () => {
    expect(src).toContain('https://reka-ui.com/docs/utilities/primitive')
    expect(src).toContain('APG: none (native file input)')
    expect(src).toContain('https://www.w3.org/WAI/ARIA/apg/patterns/button/')
    expect(src).not.toContain('STUB')
  })

  it('a UiButton carries the testid; the native input is hidden, out of the Tab order and keeps the accept list', () => {
    const w = mountField()
    const b = w.get('[data-testid="choose-logo"]')
    expect(b.element.tagName).toBe('BUTTON')
    expect(b.attributes('type')).toBe('button')
    expect(b.text()).toContain('Upload')
    const input = w.get('[data-testid="file-logo"]')
    expect(input.attributes('type')).toBe('file')
    expect(input.attributes('accept')).toBe('image/png,image/jpeg,image/gif')
    expect(DEFAULT_ACCEPT).toBe('image/png,image/jpeg,image/gif')
    expect(DEFAULT_MAX_BYTES).toBe(2 * 1024 * 1024)
    expect(input.attributes('tabindex')).toBe('-1')
    expect(input.attributes('aria-hidden')).toBe('true')
    expect(input.classes()).toContain('sr-only')
    expect(w.findAll('[tabindex="0"], button, input:not([tabindex="-1"])').length).toBe(1)
    w.unmount()
  })

  it('Enter on key down opens the picker once (a click in the same task is ignored; a later real click opens it)', async () => {
    const w = mountField()
    const input = w.get('input').element as HTMLInputElement
    const open = vi.spyOn(input, 'click').mockImplementation(() => {})
    const b = w.get('button').element
    b.focus()
    const down = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })
    b.dispatchEvent(down)
    expect(down.defaultPrevented).toBe(true)
    expect(open).toHaveBeenCalledTimes(1)
    b.dispatchEvent(new MouseEvent('click', { bubbles: true })) // a browser's own activation click, same task
    expect(open).toHaveBeenCalledTimes(1)
    await new Promise((r) => setTimeout(r, 0))
    b.dispatchEvent(new MouseEvent('click', { bubbles: true })) // the user clicks later
    expect(open).toHaveBeenCalledTimes(2)
    w.unmount()
  })

  it('Space opens the picker on key up, once', () => {
    const w = mountField()
    const input = w.get('input').element as HTMLInputElement
    const open = vi.spyOn(input, 'click').mockImplementation(() => {})
    const b = w.get('button').element
    b.focus()
    const down = new KeyboardEvent('keydown', { key: ' ', bubbles: true, cancelable: true })
    b.dispatchEvent(down)
    expect(down.defaultPrevented).toBe(true)
    expect(open).not.toHaveBeenCalled()
    keyup(b, ' ')
    expect(open).toHaveBeenCalledTimes(1)
    b.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    expect(open).toHaveBeenCalledTimes(1)
    w.unmount()
  })

  it('a pointer click opens the picker; loading and disabled do not', async () => {
    const w = mountField()
    const open = vi.spyOn(w.get('input').element as HTMLInputElement, 'click').mockImplementation(() => {})
    await w.get('button').trigger('click')
    expect(open).toHaveBeenCalledTimes(1)
    await w.setProps({ loading: true, loadingText: 'Uploading' })
    expect(w.get('button').text()).toBe('Uploading')
    expect(w.get('button').attributes()).toHaveProperty('disabled')
    keydown(w.get('button').element, 'Enter')
    expect(open).toHaveBeenCalledTimes(1)
    w.unmount()
  })

  it('a good file is emitted as select(file, event) with event.target.files[0] the same File, and the input is emptied', () => {
    const w = mountField()
    const input = w.get('input').element as HTMLInputElement
    const file = new File(['x'], 'logo.png', { type: 'image/png' })
    choose(input, file)
    const [got, ev] = w.emitted('select')![0] as [File, Event]
    expect(got).toBe(file)
    expect((ev.target as HTMLInputElement).files![0]).toBe(file)
    expect(input.value).toBe('')
    expect(w.emitted('reject')).toBeUndefined()
    w.unmount()
  })

  it('a wrong type or a file over 2 MB is rejected with the BrandForm and ProfileForm message, tied to the button', async () => {
    const w = mountField({ help: 'Shown in the header and on booking pages.' })
    const input = w.get('input').element as HTMLInputElement
    choose(input, new File(['x'], 'logo.svg', { type: 'image/svg+xml' }))
    await w.vm.$nextTick()
    expect(w.emitted('reject')![0][1]).toBe('type')
    const err = w.get('[data-part="error"]')
    expect(err.text()).toBe('Error: ' + MESSAGE)
    const described = w.get('button').attributes('aria-describedby')!.split(' ')
    expect(described).toContain(err.attributes('id'))
    expect(described.length).toBe(2) // help and error
    choose(input, new File([new Uint8Array(DEFAULT_MAX_BYTES + 1)], 'big.png', { type: 'image/png' }))
    await w.vm.$nextTick()
    expect(w.emitted('reject')![1][1]).toBe('size')
    expect(w.emitted('select')).toBeUndefined()
    // A good file clears the message; a screen error shows in the same place.
    choose(input, new File(['x'], 'logo.gif', { type: 'image/gif' }))
    await w.vm.$nextTick()
    expect(w.find('[data-part="error"]').exists()).toBe(false)
    await w.setProps({ error: 'Could not upload the image. Try again.' })
    expect(w.get('[data-part="error"]').text()).toContain('Could not upload the image. Try again.')
    w.unmount()
  })

  it('accepts() reads MIME types, type/* and .ext; image/jpeg also takes image/jpg', () => {
    const f = (name: string, type: string) => ({ name, type })
    expect(accepts(f('a.jpg', 'image/jpg'), DEFAULT_ACCEPT)).toBe(true)
    expect(accepts(f('a.jpeg', 'image/jpeg'), DEFAULT_ACCEPT)).toBe(true)
    expect(accepts(f('a.webp', 'image/webp'), DEFAULT_ACCEPT)).toBe(false)
    expect(accepts(f('a.webp', 'image/webp'), 'image/*')).toBe(true)
    expect(accepts(f('notes.CSV', ''), '.csv')).toBe(true)
    expect(accepts(f('a.pdf', 'application/pdf'), '')).toBe(true)
  })
})
