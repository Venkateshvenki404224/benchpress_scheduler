// @vitest-environment jsdom
// In an embed every popup must render inside the guest root whose height GuestShell posts (31 2.5.5 item 1); outside
// an embed popups go to <body> as before. fe2's T-30 and T-33 rely on this.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, ref } from 'vue'
import { injectConfigProviderContext } from 'reka-ui'
import UiProvider, { dirOf, GUEST_ROOT_SELECTOR } from '../../UiProvider.vue'
import UiDialog from '../../UiDialog.vue'
import UiPopover from '../../UiPopover.vue'
import { q, until } from './helpers'

const Page = defineComponent({
  components: { UiProvider, UiDialog, UiPopover },
  props: { embed: Boolean },
  setup() {
    return { open: ref(false) }
  },
  template: `<UiProvider :embed="embed">
    <div data-testid="guest-shell" id="root">
      <button id="o" @click="open = true">Open</button>
      <UiDialog v-model:open="open" title="Cancel booking" data-testid="dlg"><p>Body</p></UiDialog>
      <UiPopover title="Zone" data-testid="pop"><template #trigger><button id="t">Zone</button></template><p>List</p></UiPopover>
    </div>
  </UiProvider>`,
})

describe('UiProvider', () => {
  it('embed: dialogs and popovers render inside the guest root', async () => {
    expect(GUEST_ROOT_SELECTOR).toBe('[data-testid="guest-shell"]')
    const w = mount(Page, { attachTo: document.body, props: { embed: true } })
    await w.get('#o').trigger('click')
    const dlg = await until(() => q('[data-testid=dlg]'))
    expect(q('#root')!.contains(dlg)).toBe(true)
    w.unmount()
    const w2 = mount(Page, { attachTo: document.body, props: { embed: true } })
    await w2.get('#t').trigger('click')
    const pop = await until(() => q('#root [role=dialog]'))
    expect(pop.textContent).toContain('List')
    w2.unmount()
  })

  it('not an embed: popups go to <body>, outside the page root', async () => {
    const w = mount(Page, { attachTo: document.body, props: { embed: false } })
    await w.get('#o').trigger('click')
    const dlg = await until(() => q('[data-testid=dlg]'))
    expect(q('#root')!.contains(dlg)).toBe(false)
    expect(document.body.contains(dlg)).toBe(true)
    w.unmount()
  })

  it('locale from props or boot.lang (else en), dir from the locale, translations through __()', () => {
    type Ctx = { locale: { value: string }; dir: { value: string }; translate: (key: string, params?: object) => string }
    let ctx = null as unknown as Ctx
    const Probe = defineComponent({ setup: () => { ctx = injectConfigProviderContext() as unknown as Ctx; return () => null } })
    mount(defineComponent({ components: { UiProvider, Probe }, template: '<UiProvider><Probe /></UiProvider>' }))
    expect(ctx.locale.value).toBe('en')
    expect(ctx.dir.value).toBe('ltr')
    expect(ctx.translate('toastLabel')).toBe('Notification')
    expect(ctx.translate('paginationPage', { page: 3 })).toBe('Page 3')
    mount(defineComponent({ components: { UiProvider, Probe }, template: '<UiProvider locale="ar-EG"><Probe /></UiProvider>' }))
    expect(ctx.locale.value).toBe('ar-EG')
    expect(ctx.dir.value).toBe('rtl')
    expect(dirOf('he')).toBe('rtl')
    expect(dirOf('en-GB')).toBe('ltr')
  })
})
