// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'
import UiDialog from '../../UiDialog.vue'
import { press, q, tick, until } from './helpers'

const Host = defineComponent({
  components: { UiDialog },
  props: { dismissible: { type: Boolean, default: true } },
  setup() {
    return { open: ref(false), closed: ref(0) }
  },
  template: `<div>
    <button id="opener" @click="open = true">Open</button>
    <UiDialog v-model:open="open" title="Edit team" description="Name and members" :dismissible="dismissible" data-testid="dlg" @close="closed++">
      <input id="name" />
      <template #actions><button id="save">Save</button></template>
    </UiDialog>
  </div>`,
})

describe('UiDialog', () => {
  it('opens as a named modal dialog with the testid on the panel, traps focus, closes on Escape and returns focus', async () => {
    const w = mount(Host, { attachTo: document.body })
    const opener = w.get('#opener').element as HTMLElement
    opener.focus()
    await w.get('#opener').trigger('click')
    const dlg = await until(() => q('[data-testid=dlg]'))
    expect(dlg.getAttribute('role')).toBe('dialog')
    expect(document.getElementById(dlg.getAttribute('aria-labelledby')!)!.textContent).toBe('Edit team')
    expect(document.getElementById(dlg.getAttribute('aria-describedby')!)!.textContent).toBe('Name and members')
    await until(() => dlg.contains(document.activeElement))
    expect(q('button[aria-label=Close]')).not.toBeNull()
    expect(q('#save')).not.toBeNull()
    press('Escape')
    await until(() => !q('[data-testid=dlg]'))
    expect((w.vm as unknown as { closed: number }).closed).toBe(1)
    await until(() => document.activeElement === opener)
    w.unmount()
  })

  it('dismissible=false: Escape keeps it open and there is no close button', async () => {
    const w = mount(Host, { attachTo: document.body, props: { dismissible: false } })
    await w.get('#opener').trigger('click')
    const dlg = await until(() => q('[data-testid=dlg]'))
    await tick()
    press('Escape', dlg)
    await tick(50)
    expect(q('[data-testid=dlg]')).not.toBeNull()
    expect(q('button[aria-label=Close]')).toBeNull()
    w.unmount()
  })
})
