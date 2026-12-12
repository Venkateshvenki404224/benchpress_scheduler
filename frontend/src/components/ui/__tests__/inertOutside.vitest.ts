// @vitest-environment jsdom
// T56-13 and T56-26 (gate 19, axe): an open UiSelect list leaves nothing focusable inside the aria-hidden page (the
// page is inert while it is open, and not after), and the UiCombobox listbox owns only options and groups (its
// "Keep typing" line is read with the field instead).
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { defineComponent, h } from 'vue'
import { UiCombobox, UiSelect } from '..'
import { inertOthers } from '../inertOutside'
import { press, q, tick, until } from './wave0a/helpers'

let w: VueWrapper | undefined
afterEach(() => {
  w?.unmount()
  w = undefined
  document.body.replaceChildren()
})

describe('inertOthers', () => {
  it('makes every sibling along the path to <body> inert, counts nested calls and leaves earlier inert alone', () => {
    document.body.innerHTML =
      '<a id="skip" href="#main">Skip</a><div id="app"><header><a href="/x">X</a></header><main id="main"></main></div>' +
      '<div id="pre" inert></div><div id="portal"><div id="list"></div><div id="sib"></div></div><script></script>'
    const list = q('#list')!
    const undo1 = inertOthers(list)
    for (const id of ['skip', 'app', 'pre', 'sib']) expect(q('#' + id)!.hasAttribute('inert'), id).toBe(true)
    expect(q('#portal')!.hasAttribute('inert')).toBe(false)
    expect(list.hasAttribute('inert')).toBe(false)
    expect(document.body.querySelector('script')!.hasAttribute('inert')).toBe(false)

    const undo2 = inertOthers(list) // a second open surface on the same path
    undo1()
    expect(q('#app')!.hasAttribute('inert')).toBe(true) // still held by the second
    undo2()
    for (const id of ['skip', 'app', 'sib']) expect(q('#' + id)!.hasAttribute('inert'), id).toBe(false)
    expect(q('#pre')!.hasAttribute('inert')).toBe(true) // was inert before: untouched
    undo2() // twice is harmless
    expect(q('#app')!.hasAttribute('inert')).toBe(false)
  })
})

describe('UiSelect: the page is inert while the list is open (T56-13)', () => {
  it('open: links outside are inert; Escape: nothing inert and focus back on the trigger', async () => {
    const Page = defineComponent({
      setup: () => () =>
        h('div', { id: 'app' }, [
          h('a', { id: 'skip', href: '#main' }, 'Skip to content'),
          h('main', { id: 'main', tabindex: '-1' }, [
            h(UiSelect, { options: [{ label: '15 min', value: 15 }, { label: '30 min', value: 30 }], modelValue: 30, label: 'Duration', 'data-testid': 'f-duration' }),
          ]),
        ]),
    })
    w = mount(Page, { attachTo: document.body })
    const trig = q('[data-testid="f-duration"]')!
    trig.focus()
    press('Enter', trig)
    const list = await until(() => q('[role="listbox"]'))
    await until(() => q('#skip')!.closest('[inert]')) // the page around the list (VTU mounts it in its own div)
    expect(list.closest('[inert]')).toBeNull()

    press('Escape', document.activeElement || list)
    await until(() => !q('[role="listbox"]'))
    await tick()
    expect(document.querySelectorAll('[inert]').length).toBe(0)
    expect(document.activeElement).toBe(trig)
  })

  it('unmounting while open leaves nothing inert', async () => {
    w = mount(UiSelect, { attachTo: document.body, props: { options: [{ label: 'One', value: 1 }], modelValue: 1, label: 'N' } })
    const outside = document.createElement('a')
    outside.href = '/x'
    document.body.prepend(outside)
    const trig = w.get('button[role="combobox"]')
    await trig.trigger('keydown', { key: 'Enter' })
    await until(() => q('[role="listbox"]'))
    await until(() => outside.hasAttribute('inert'))
    w.unmount()
    w = undefined
    expect(outside.hasAttribute('inert')).toBe(false)
  })
})

describe('UiCombobox: the listbox owns only options and groups (T56-26)', () => {
  it('with more rows than shown, the "Keep typing" line is hidden in the list and read with the field', async () => {
    const zones = Array.from({ length: 120 }, (_, i) => ({ label: `Zone/City_${i}`, value: `Zone/City_${i}` }))
    w = mount(UiCombobox, { attachTo: document.body, props: { options: zones, label: 'Time zone', modelValue: null, 'data-testid': 'f-timezone' } })
    const input = w.get('input')
    await input.trigger('focus')
    await w.get('button').trigger('click')
    const list = await until(() => q('[role="listbox"]'))
    await tick()
    // Every element child of the listbox (through presentational wrappers) is a group or an option, or hidden.
    const owned = Array.from(list.querySelectorAll(':scope > *, :scope > [role="presentation"] > *')).filter(
      (el) => !['STYLE', 'SCRIPT'].includes(el.tagName) && el.getAttribute('role') !== 'presentation',
    )
    expect(owned.length).toBeGreaterThan(0)
    for (const el of owned) expect(['group', 'option'].includes(el.getAttribute('role') || '') || el.getAttribute('aria-hidden') === 'true', el.outerHTML.slice(0, 80)).toBe(true)
    expect(list.querySelector('[aria-disabled]:not([role])')).toBeNull()
    const ids = (input.attributes('aria-describedby') || '').split(' ').filter(Boolean)
    const told = ids.map((id) => document.getElementById(id)?.textContent || '').join(' ')
    expect(told).toContain('Keep typing to narrow the list')
    expect(document.getElementById(ids[ids.length - 1])!.closest('[role="listbox"]')).toBeNull()
  })
})
