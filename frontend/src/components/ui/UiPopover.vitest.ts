// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import UiPopover from './UiPopover.vue'

describe('UiPopover', () => {
  it('opens, closes on Escape and returns focus to the trigger', async () => {
    const w = mount(UiPopover, {
      attachTo: document.body,
      props: { title: 'Pick' },
      slots: { trigger: '<button id="t">Open</button>', default: '<button id="inner">Inside</button>' },
    })
    const trigger = w.find('#t').element as HTMLElement
    trigger.focus()
    await w.find('#t').trigger('click')
    await nextTick()
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    await new Promise((r) => setTimeout(r, 30))
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    expect(document.activeElement).toBe(trigger)
    w.unmount()
  })

  it('closes on outside pointer down', async () => {
    const w = mount(UiPopover, { attachTo: document.body, slots: { trigger: '<button id="t">Open</button>', default: 'Body' } })
    await w.find('#t').trigger('click')
    await nextTick()
    expect(document.body.querySelector('[role="dialog"]')).not.toBeNull()
    await new Promise((r) => setTimeout(r, 30))
    document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))
    await new Promise((r) => setTimeout(r, 30))
    expect(document.body.querySelector('[role="dialog"]')).toBeNull()
    w.unmount()
  })
})
