// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'
import UiAlertDialog from '../../UiAlertDialog.vue'
import { press, q, tick, until } from './helpers'

const Host = defineComponent({
  components: { UiAlertDialog },
  setup() {
    const open = ref(false)
    const log = ref<string[]>([])
    return { open, log }
  },
  template: `<div>
    <button id="opener" @click="open = true">Delete</button>
    <UiAlertDialog v-model:open="open" title="Delete this webhook?" description="Bookings stop being sent."
      confirm-label="Delete webhook" confirm-testid="yes" cancel-testid="no" data-testid="ask"
      @confirm="log.push('confirm')" @cancel="log.push('cancel')" />
  </div>`,
})

describe('UiAlertDialog', () => {
  it('renders role=alertdialog, named and described, with focus on the cancel button', async () => {
    const w = mount(Host, { attachTo: document.body })
    await w.get('#opener').trigger('click')
    const dlg = await until(() => q('[data-testid=ask]'))
    expect(dlg.getAttribute('role')).toBe('alertdialog')
    expect(document.getElementById(dlg.getAttribute('aria-labelledby')!)!.textContent).toBe('Delete this webhook?')
    expect(document.getElementById(dlg.getAttribute('aria-describedby')!)!.textContent).toBe('Bookings stop being sent.')
    const cancel = q('[data-testid=no]')!
    await until(() => document.activeElement === cancel)
    expect(cancel.textContent).toContain('Cancel')
    expect(q('[data-testid=yes]')!.getAttribute('data-variant')).toBe('danger')
    w.unmount()
  })

  it('confirm emits confirm and stays open; Cancel closes, emits cancel and returns focus', async () => {
    const w = mount(Host, { attachTo: document.body })
    const opener = w.get('#opener').element as HTMLElement
    opener.focus()
    await w.get('#opener').trigger('click')
    await until(() => q('[data-testid=yes]'))
    q('[data-testid=yes]')!.click()
    await tick()
    const vm = w.vm as unknown as { log: string[]; open: boolean }
    expect(vm.log).toEqual(['confirm'])
    expect(q('[data-testid=ask]')).not.toBeNull()
    q('[data-testid=no]')!.click()
    await until(() => !q('[data-testid=ask]'))
    expect(vm.log).toEqual(['confirm', 'cancel'])
    await until(() => document.activeElement === opener)
    w.unmount()
  })

  it('Escape cancels', async () => {
    const w = mount(Host, { attachTo: document.body })
    await w.get('#opener').trigger('click')
    await until(() => document.activeElement === q('[data-testid=no]'))
    press('Escape')
    await until(() => !q('[data-testid=ask]'))
    expect((w.vm as unknown as { log: string[] }).log).toEqual(['cancel'])
    w.unmount()
  })
})
