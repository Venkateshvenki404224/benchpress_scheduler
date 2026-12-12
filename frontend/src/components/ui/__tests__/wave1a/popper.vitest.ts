// @vitest-environment jsdom
// Kit wave 1a (plan 40 T-15): the popper wrappers at run time. Each passes avoidCollisions, collisionPadding 8 and
// fallbackAxisSideDirection 'start' to its Reka content part and registers the open content in popups.ts, so the
// embed frame can grow (31 section 2.5.5). UiTooltip waits 800 ms on hover and opens at once on keyboard focus.
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { defineComponent, h, nextTick, ref } from 'vue'
import { DropdownMenuContent, PopoverContent, SelectContent, TooltipContent, TooltipProvider } from 'reka-ui'
import { UiMenu, UiPopover, UiSelect, UiTooltip } from '../..'
import { openPopups } from '../../popups'
import { press, q, tick, until } from '../wave0a/helpers'

let w: VueWrapper | undefined
afterEach(() => {
  w?.unmount()
  w = undefined
  document.body.replaceChildren()
})

function expectPopperDefaults(props: { avoidCollisions?: unknown; collisionPadding?: unknown; fallbackAxisSideDirection?: unknown }) {
  expect(props.avoidCollisions).toBe(true)
  expect(props.collisionPadding).toBe(8)
  expect(props.fallbackAxisSideDirection).toBe('start')
}

describe('popper defaults and the popup registry', () => {
  it('UiPopover: content props, registered while open, gone when closed', async () => {
    const Host = defineComponent({
      setup() {
        const open = ref(false)
        return () =>
          h(UiPopover, { open: open.value, 'onUpdate:open': (v: boolean) => (open.value = v), title: 'Filter' }, {
            trigger: () => h('button', { id: 't' }, 'Open'),
            default: () => h('p', 'Body'),
          })
      },
    })
    w = mount(Host, { attachTo: document.body })
    expect(openPopups.size).toBe(0)
    await w.get('#t').trigger('click')
    await until(() => q('[role="dialog"]'))
    expectPopperDefaults(w.getComponent(PopoverContent).props())
    await until(() => openPopups.size === 1)
    press('Escape', document)
    await until(() => !q('[role="dialog"]'))
    await until(() => openPopups.size === 0)
  })

  it('UiMenu: content props; Enter opens it; testids, disabled, radio items and onSelect; Escape returns focus', async () => {
    let picked = ''
    w = mount(UiMenu, {
      attachTo: document.body,
      props: {
        ariaLabel: 'Actions',
        groups: [
          { label: 'Do', items: [{ label: 'Copy link', testid: 'm-copy', onSelect: () => (picked = 'copy') }, { label: 'Delete', testid: 'm-del', disabled: true }] },
          { label: 'Theme', radio: true, items: [{ label: 'Light', checked: true }, { label: 'Dark' }] },
        ],
      },
      slots: { trigger: '<button id="mt">Menu</button>' },
    })
    const trigger = w.get('#mt').element as HTMLElement
    trigger.focus()
    await w.get('#mt').trigger('keydown', { key: 'Enter' })
    const menu = await until(() => q('[role="menu"]'))
    expect(menu.getAttribute('aria-label')).toBe('Actions')
    expectPopperDefaults(w.getComponent(DropdownMenuContent).props())
    await until(() => openPopups.size === 1)
    expect([...openPopups][0].contains(menu)).toBe(true)
    expect(q('[data-testid="m-copy"]')?.getAttribute('role')).toBe('menuitem')
    expect(q('[data-testid="m-del"]')?.hasAttribute('data-disabled')).toBe(true)
    const radios = document.body.querySelectorAll('[role="menuitemradio"]')
    expect([...radios].map((r) => r.getAttribute('aria-checked'))).toEqual(['true', 'false'])
    q('[data-testid="m-copy"]')!.click()
    await tick()
    expect(picked).toBe('copy')
    await until(() => !q('[role="menu"]'))
    await until(() => openPopups.size === 0)
    // Escape closes and focus returns to the trigger
    trigger.focus()
    await w.get('#mt').trigger('keydown', { key: 'Enter' })
    await until(() => q('[role="menu"]'))
    press('Escape')
    await until(() => !q('[role="menu"]'))
    await until(() => document.activeElement === trigger)
  })

  it('UiSelect: content props and registration while the list is open', async () => {
    w = mount(UiSelect, { attachTo: document.body, props: { options: [{ label: 'One', value: 1 }, { label: 'Two', value: 2 }], modelValue: 1, label: 'N' } })
    const trig = w.get('button[role="combobox"]')
    await trig.trigger('keydown', { key: 'Enter' })
    await until(() => q('[role="listbox"]'))
    expectPopperDefaults(w.getComponent(SelectContent).props())
    await until(() => openPopups.size === 1)
  })
})

describe('UiTooltip timing', () => {
  it('waits 800 ms by default on hover', () => {
    w = mount(UiTooltip, { props: { text: 'Hint' }, slots: { default: '<button>Do</button>' } })
    expect(w.getComponent(TooltipProvider).props('delayDuration')).toBe(800)
  })

  it('opens at once on keyboard focus and closes on Escape; content keeps the popper defaults', async () => {
    w = mount(UiTooltip, { attachTo: document.body, props: { text: 'Connect Google first' }, slots: { default: '<button id="tt">Meet</button>' } })
    const t0 = Date.now()
    await w.get('#tt').trigger('focus')
    await until(() => q('[role="tooltip"]'), 300)
    expect(Date.now() - t0).toBeLessThan(300)
    expect(q('[role="tooltip"]')?.textContent).toContain('Connect Google first')
    expectPopperDefaults(w.getComponent(TooltipContent).props())
    press('Escape', document)
    await nextTick()
    await until(() => !q('[role="tooltip"]'))
  })

  it('does not open before 800 ms of hover, and opens after it', async () => {
    w = mount(UiTooltip, { attachTo: document.body, props: { text: 'Later' }, slots: { default: '<button id="th">Hover</button>' } })
    await w.get('#th').trigger('pointermove', { pointerType: 'mouse' })
    await tick(500)
    expect(q('[role="tooltip"]')).toBeNull()
    await until(() => q('[role="tooltip"]'), 1000)
  })
})
