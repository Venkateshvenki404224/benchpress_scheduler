// @vitest-environment jsdom
// UiOrderedList (A-11, 44-ux.md §2.4): a labelled list of rows with Move up, Move down and Remove buttons; focus stays
// on the moved row's button, the end buttons are aria-disabled (still focusable), Remove moves focus to a neighbour,
// and a polite status names every change.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import { defineComponent, h, nextTick, ref } from 'vue'
import src from '../UiOrderedList.vue?raw'
import UiOrderedList from '../UiOrderedList.vue'
import UiAvatar from '../UiAvatar.vue'

const tick = () => new Promise((r) => setTimeout(r, 20))

type Host = { host: string; display_name: string }
const HOSTS: Host[] = [
  { host: 'demo.host1@example.com', display_name: 'Demo Host One' },
  { host: 'demo.host2@example.com', display_name: 'Demo Host Two' },
  { host: 'demo.host3@example.com', display_name: 'Demo Host Three' },
]

function mountList(props: Record<string, unknown> = {}, slots: Record<string, any> = {}) {
  const rows = ref<Host[]>(HOSTS.slice())
  const emptied = ref(0)
  const Harness = defineComponent({
    setup() {
      return () =>
        h(
          UiOrderedList as any,
          {
            modelValue: rows.value,
            'onUpdate:modelValue': (v: Host[]) => (rows.value = v),
            onEmpty: () => emptied.value++,
            itemKey: 'host',
            itemLabel: 'display_name',
            label: 'Hosts',
            testid: 'rf-host',
            numbered: true,
            'data-testid': 'rf-hosts-list',
            ...props,
          },
          slots,
        )
    },
  })
  const w = mount(Harness, { attachTo: document.body })
  return { w, rows, emptied }
}
const btn = (w: any, id: string) => w.find(`[data-testid="${id}"]`)
const names = (rows: { value: Host[] }) => rows.value.map((r) => r.display_name)

describe('UiOrderedList', () => {
  it('names Reka, the APG button pattern and the keyboard in its header', () => {
    expect(src).toContain('https://reka-ui.com/docs/utilities/primitive')
    expect(src).toContain('https://www.w3.org/WAI/ARIA/apg/patterns/button/')
    expect(src).toMatch(/Keyboard:/)
    expect(src).toMatch(/from 'reka-ui'/)
  })

  it('is a labelled list of rows with the screen testids, numbers hidden from readers and named buttons', () => {
    const { w } = mountList()
    const list = w.find('[role="list"]')
    expect(list.element.tagName).toBe('UL')
    expect(list.attributes('aria-label')).toBe('Hosts')
    expect(list.attributes('data-testid')).toBe('rf-hosts-list')
    expect(w.findAll('li').length).toBe(3)
    expect(btn(w, 'rf-host-1').exists()).toBe(true)
    const up = btn(w, 'rf-host-up-1')
    expect(up.element.tagName).toBe('BUTTON')
    expect(up.attributes('aria-label')).toBe('Move Demo Host Two up')
    expect(btn(w, 'rf-host-down-1').attributes('aria-label')).toBe('Move Demo Host Two down')
    expect(btn(w, 'rf-host-remove-1').attributes('aria-label')).toBe('Remove Demo Host Two')
    const num = w.find('li span[aria-hidden="true"]')
    expect(num.text()).toBe('1')
    expect(num.classes()).toContain('tabular-nums')
    // Polite status, testid derived from the prefix.
    const status = btn(w, 'rf-hosts-status')
    expect(status.attributes('role')).toBe('status')
    expect(status.attributes('aria-live')).toBe('polite')
    w.unmount()
  })

  it('moves a row, keeps focus on the same button in the moved row and announces the new place', async () => {
    const { w, rows } = mountList()
    ;(btn(w, 'rf-host-up-2').element as HTMLElement).focus()
    await btn(w, 'rf-host-up-2').trigger('click')
    await tick()
    expect(names(rows)).toEqual(['Demo Host One', 'Demo Host Three', 'Demo Host Two'])
    expect(document.activeElement).toBe(btn(w, 'rf-host-up-1').element)
    expect((document.activeElement as HTMLElement).getAttribute('aria-label')).toBe('Move Demo Host Three up')
    expect(btn(w, 'rf-hosts-status').text()).toBe('Demo Host Three is now number 2 of 3.')

    await btn(w, 'rf-host-down-0').trigger('click')
    await tick()
    expect(names(rows)).toEqual(['Demo Host Three', 'Demo Host One', 'Demo Host Two'])
    expect(document.activeElement).toBe(btn(w, 'rf-host-down-1').element)
    expect(btn(w, 'rf-hosts-status').text()).toBe('Demo Host One is now number 2 of 3.')
    w.unmount()
  })

  it('keeps the end buttons focusable but aria-disabled, and they do nothing', async () => {
    const { w, rows } = mountList()
    const firstUp = btn(w, 'rf-host-up-0')
    const lastDown = btn(w, 'rf-host-down-2')
    expect(firstUp.attributes('aria-disabled')).toBe('true')
    expect(lastDown.attributes('aria-disabled')).toBe('true')
    expect(firstUp.attributes('disabled')).toBeUndefined()
    expect(btn(w, 'rf-host-up-1').attributes('aria-disabled')).toBeUndefined()
    ;(firstUp.element as HTMLElement).focus()
    await firstUp.trigger('click')
    await lastDown.trigger('click')
    await tick()
    expect(names(rows)).toEqual(HOSTS.map((x) => x.display_name))
    expect(document.activeElement).toBe(firstUp.element)
    w.unmount()
  })

  it('removes a row, moves focus to the next Remove (or the previous one) and emits empty after the last', async () => {
    const { w, rows, emptied } = mountList()
    await btn(w, 'rf-host-remove-1').trigger('click')
    await tick()
    expect(names(rows)).toEqual(['Demo Host One', 'Demo Host Three'])
    expect(document.activeElement).toBe(btn(w, 'rf-host-remove-1').element)
    expect(btn(w, 'rf-hosts-status').text()).toBe('Demo Host Two removed.')
    await btn(w, 'rf-host-remove-1').trigger('click')
    await tick()
    expect(document.activeElement).toBe(btn(w, 'rf-host-remove-0').element)
    expect(emptied.value).toBe(0)
    await btn(w, 'rf-host-remove-0').trigger('click')
    await tick()
    expect(rows.value).toEqual([])
    expect(emptied.value).toBe(1)
    expect(w.find('[role="list"]').exists()).toBe(false)
    // The status stays in the page so the last removal is still read.
    expect(btn(w, 'rf-hosts-status').text()).toBe('Demo Host One removed.')
    w.unmount()
  })

  it('hides the move buttons when not movable, takes slots and an explicit status testid', async () => {
    const { w } = mountList(
      { movable: false, testid: 'host', statusTestid: 'hosts-status', numbered: false },
      {
        controls: ({ index }: { index: number }) => h('span', { 'data-testid': 'ctl-' + index }, 'Role'),
        below: ({ item, index }: { item: Host; index: number }) => h('p', { 'data-testid': 'below-' + index }, item.host),
        empty: () => h('p', { 'data-testid': 'hosts-empty' }, 'No hosts yet.'),
      },
    )
    expect(btn(w, 'host-up-0').exists()).toBe(false)
    expect(btn(w, 'host-down-0').exists()).toBe(false)
    expect(btn(w, 'host-remove-0').exists()).toBe(true)
    expect(btn(w, 'ctl-2').text()).toBe('Role')
    expect(btn(w, 'below-0').text()).toBe('demo.host1@example.com')
    expect(btn(w, 'hosts-status').exists()).toBe(true)
    expect(w.find('li span[aria-hidden="true"].tabular-nums').exists()).toBe(false)
    for (const i of [2, 1, 0]) await btn(w, `host-remove-${i}`).trigger('click')
    await nextTick()
    expect(btn(w, 'hosts-empty').text()).toBe('No hosts yet.')
    w.unmount()
  })

  // Design review R1 item 8 (DR1-08): two hosts with the same initials ("DT") looked alike; a row's photo shows.
  it("shows each row's photo by default and its initials when it has none; avatar false hides the circle", () => {
    const rows = [
      { host: 'h2', display_name: 'Demo Host Two', photo: '/files/two.png' },
      { host: 'h3', display_name: 'Demo Host Three', photo: '' },
    ]
    const { w } = mountList({ modelValue: rows, 'onUpdate:modelValue': () => {} })
    const avatars = w.findAllComponents(UiAvatar)
    expect(avatars.map((a) => a.props('src'))).toEqual(['/files/two.png', null])
    expect(avatars.map((a) => a.props('name'))).toEqual(['Demo Host Two', 'Demo Host Three'])
    expect(avatars.every((a) => a.props('decorative'))).toBe(true)
    expect(avatars[1].text()).toBe('DT')
    w.unmount()
    const picked = mountList({ modelValue: rows, 'onUpdate:modelValue': () => {}, itemImage: (r: Host) => r.host === 'h3' ? '/files/three.png' : '' })
    expect(picked.w.findAllComponents(UiAvatar).map((a) => a.props('src'))).toEqual([null, '/files/three.png'])
    picked.w.unmount()
    const none = mountList({ modelValue: rows, 'onUpdate:modelValue': () => {}, avatar: false })
    expect(none.w.findAllComponents(UiAvatar)).toHaveLength(0)
    none.w.unmount()
  })

  it('disables every button natively while disabled', () => {
    const { w } = mountList({ disabled: true })
    for (const id of ['rf-host-up-1', 'rf-host-down-1', 'rf-host-remove-1']) {
      expect(btn(w, id).attributes('disabled')).toBeDefined()
    }
    w.unmount()
  })
})
