// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'
import UiDrawer from '../../UiDrawer.vue'
import { press, q, until } from './helpers'

const Host = defineComponent({
  components: { UiDrawer },
  props: { side: { type: String, default: 'start' } },
  setup() {
    return { open: ref(false) }
  },
  template: `<div>
    <button id="toggle" @click="open = true">Menu</button>
    <UiDrawer v-model:open="open" :side="side" size="sm" title="Menu" hide-title close-label="Close menu"
      close-testid="sidebar-collapse" data-testid="nav-drawer">
      <a id="first" href="/a">Dashboard</a><a id="last" href="/b">Bookings</a>
      <template #footer><button id="foot">Log out</button></template>
    </UiDrawer>
  </div>`,
})

describe('UiDrawer', () => {
  it.each(['start', 'end', 'left', 'right', 'bottom'])('side %s: a modal dialog named by its title', async (side) => {
    const w = mount(Host, { attachTo: document.body, props: { side } })
    await w.get('#toggle').trigger('click')
    const d = await until(() => q('[data-testid=nav-drawer]'))
    expect(d.getAttribute('role')).toBe('dialog')
    expect(document.getElementById(d.getAttribute('aria-labelledby')!)!.textContent).toBe('Menu')
    expect(d.className).toContain(side === 'bottom' ? 'bottom-0' : side === 'start' ? 'start-0' : side === 'end' ? 'end-0' : `${side}-0`)
    w.unmount()
  })

  it('traps focus inside, closes on Escape and returns focus to the opener', async () => {
    const w = mount(Host, { attachTo: document.body })
    const toggle = w.get('#toggle').element as HTMLElement
    toggle.focus()
    await w.get('#toggle').trigger('click')
    const d = await until(() => q('[data-testid=nav-drawer]'))
    await until(() => d.contains(document.activeElement))
    const close = q('[data-testid=sidebar-collapse]')!
    expect(close.getAttribute('aria-label')).toBe('Close menu')
    // Tab from the last focusable wraps to the first (Reka FocusScope, trapped)
    const foot = q('#foot')!
    foot.focus()
    press('Tab', foot)
    await until(() => document.activeElement === close)
    press('Tab', close, { shiftKey: true })
    await until(() => document.activeElement === foot)
    expect(d.contains(document.activeElement)).toBe(true)
    press('Escape')
    await until(() => !q('[data-testid=nav-drawer]'))
    await until(() => document.activeElement === toggle)
    w.unmount()
  })

  it('the close button closes it', async () => {
    const w = mount(Host, { attachTo: document.body })
    await w.get('#toggle').trigger('click')
    await until(() => q('[data-testid=sidebar-collapse]'))
    q('[data-testid=sidebar-collapse]')!.click()
    await until(() => !q('[data-testid=nav-drawer]'))
    expect((w.vm as unknown as { open: boolean }).open).toBe(false)
    w.unmount()
  })
})
