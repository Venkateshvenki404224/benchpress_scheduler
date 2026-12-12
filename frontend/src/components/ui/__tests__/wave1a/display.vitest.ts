// @vitest-environment jsdom
// Kit wave 1a (plan 40 T-15): UiTable, UiBadge, UiPanel, UiSkeleton, UiEmptyState, UiSeparator, UiVisuallyHidden
// and UiAvatar keep their props and data-testid pass-through and render their Reka parts.
import { afterEach, describe, expect, it } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import { h } from 'vue'
import { UiAvatar, UiBadge, UiEmptyState, UiPanel, UiSeparator, UiSkeleton, UiTable, UiVisuallyHidden } from '../..'
import { tick } from '../wave0a/helpers'

let w: VueWrapper | undefined
afterEach(() => {
  w?.unmount()
  w = undefined
})

const rows = [
  { name: 'j1', title: 'Intro call', count: 12, when: '09:00' },
  { name: 'j2', title: 'Product webinar', count: 3, when: '14:30' },
]
const columns = [
  { key: 'title', label: 'Event type' },
  { key: 'count', label: 'Bookings', align: 'right' as const, num: true },
  { key: 'when', label: 'Next' },
  { key: 'actions', label: '' },
]

describe('UiTable', () => {
  it('a native table inside, caption, column headers, row testids, slots and tabular figures', () => {
    w = mount(UiTable, {
      props: { columns, rows, rowKey: 'name', caption: 'Event types', rowTestid: (r: any) => 'row-' + r.name },
      attrs: { 'data-testid': 'et-table' },
      slots: { 'cell-actions': ({ row }: any) => h('span', { 'data-act': row.name }, 'Open') },
    })
    const root = w.get('[data-testid="et-table"]')
    const table = root.get('table')
    expect(table.get('caption').text()).toBe('Event types')
    expect(w.findAll('th').map((t) => t.attributes('scope'))).toEqual(['col', 'col', 'col', 'col'])
    expect(w.get('[data-testid="row-j2"]').text()).toContain('Product webinar')
    expect(w.find('[data-act="j1"]').exists()).toBe(true)
    const count = w.get('[data-testid="row-j1"]').findAll('td')[1]
    expect(count.classes()).toContain('tabular-nums')
    expect(count.classes()).toContain('text-end')
  })

  it('restacks under 640 px: the name and the action share the first line, other cells carry their column name', () => {
    w = mount(UiTable, { props: { columns, rows, rowKey: 'name', rowTestid: (r: any) => 'row-' + r.name } })
    expect(w.get('table').attributes('role')).toBe('table')
    expect(w.get('thead').classes()).toContain('max-sm:sr-only')
    const tr = w.get('[data-testid="row-j1"]')
    expect(tr.attributes('role')).toBe('row')
    expect(tr.classes()).toContain('max-sm:grid')
    const [name, count, when, act] = tr.findAll('td')
    expect(name.attributes('role')).toBe('cell')
    expect(name.classes()).toEqual(expect.arrayContaining(['max-sm:col-start-1', 'max-sm:row-start-1']))
    expect(act.classes()).toEqual(expect.arrayContaining(['max-sm:col-start-2', 'max-sm:row-start-1']))
    expect(count.classes()).toContain('max-sm:col-span-2')
    const label = when.get('[aria-hidden="true"]')
    expect(label.text()).toBe('Next')
    expect(label.classes()).toEqual(expect.arrayContaining(['hidden', 'max-sm:block']))
  })

  it('UiColumn.primary and UiColumn.action pick the columns; stack false keeps a plain scrolling table', () => {
    w = mount(UiTable, {
      props: { columns: [{ key: 'count', label: 'Bookings' }, { key: 'title', label: 'Event type', primary: true }, { key: 'go', label: '', action: true }], rows, rowKey: 'name' },
    })
    const [count, title, go] = w.findAll('tbody tr')[0].findAll('td')
    expect(title.classes()).toContain('max-sm:row-start-1')
    expect(go.classes()).toContain('max-sm:col-start-2')
    expect(count.classes()).toContain('max-sm:col-span-2')
    w.unmount()
    w = mount(UiTable, { props: { columns, rows, stack: false } })
    expect(w.get('table').attributes('role')).toBeUndefined()
    expect(w.get('div').classes()).toContain('overflow-x-auto')
    expect(w.html()).not.toContain('max-sm:')
  })

  it('shows the empty slot across all columns', () => {
    w = mount(UiTable, { props: { columns, rows: [] }, slots: { empty: 'No event types yet.' } })
    const td = w.get('tbody td')
    expect(td.attributes('colspan')).toBe('4')
    expect(td.text()).toBe('No event types yet.')
  })
})

describe('UiBadge', () => {
  it('words, tone and testid; legacy tones map; icon hidden', () => {
    w = mount(UiBadge, { props: { tone: 'attention', icon: 'lucide-user-x', label: 'No-show' }, attrs: { 'data-testid': 'no-show-badge', class: 'ml-1' } })
    const b = w.get('[data-testid="no-show-badge"]')
    expect(b.element.tagName).toBe('SPAN')
    expect(b.text()).toBe('No-show')
    expect(b.attributes('data-tone')).toBe('warning')
    expect(b.classes()).toContain('ml-1')
    expect(b.get('.lucide-user-x').attributes('aria-hidden')).toBe('true')
    for (const [tone, want] of [['success', 'success'], ['soft-primary', 'accent'], ['critical', 'danger'], ['nope', 'neutral'], ['neutral', 'neutral']]) {
      const x = mount(UiBadge, { props: { tone }, slots: { default: 'x' } })
      expect(x.attributes('data-tone')).toBe(want)
      x.unmount()
    }
  })
})

describe('UiPanel', () => {
  it('section with an h2 title, subtitle, actions and footer; testid on the root; flush and heading level', () => {
    w = mount(UiPanel, {
      props: { title: 'Weekly hours', subtitle: 'Asia/Kolkata', step: 2 },
      attrs: { 'data-testid': 'weekly' },
      slots: { default: 'Body', actions: '<i data-a>a</i>', footer: '<i data-f>f</i>' },
    })
    const root = w.get('[data-testid="weekly"]')
    expect(root.element.tagName).toBe('SECTION')
    expect(root.get('h2').text()).toBe('Weekly hours')
    expect(root.text()).toContain('Asia/Kolkata')
    expect(root.find('[data-a]').exists() && root.find('[data-f]').exists()).toBe(true)
    w.unmount()
    w = mount(UiPanel, { props: { title: 'T', headingLevel: 3, flush: true, as: 'div' }, slots: { default: '<table data-t></table>' } })
    expect(w.element.tagName).toBe('DIV')
    expect(w.find('h3').exists()).toBe(true)
    expect(w.get('[data-t]').element.parentElement?.className).toBe('')
  })
})

describe('UiSkeleton', () => {
  it('shows nothing until the delay, then the rows; busy and "Loading" on its own, aria-hidden inside UiDataState', async () => {
    w = mount(UiSkeleton, { props: { rows: 2, delay: 40 }, attrs: { 'data-testid': 'sk' } })
    const root = w.get('[data-testid="sk"]')
    expect(root.attributes('aria-busy')).toBe('true')
    expect(root.text()).toBe('Loading')
    expect(w.findAll('.bg-sunk').length).toBe(0)
    await tick(80)
    expect(w.findAll('.bg-sunk').length).toBe(2)
    w.unmount()
    w = mount(UiSkeleton, { props: { rows: 1, delay: 0, announce: false, height: 'h-72' } })
    expect(w.attributes('aria-hidden')).toBe('true')
    expect(w.attributes('aria-busy')).toBeUndefined()
    expect(w.get('.bg-sunk').classes()).toContain('h-72')
  })
})

describe('UiEmptyState', () => {
  it('panel: own block with an h1; inside a panel: an h3; the line and the actions; testid on the root', () => {
    w = mount(UiEmptyState, {
      props: { icon: 'lucide-calendar-plus', title: 'Create your first event type' },
      attrs: { 'data-testid': 'et-empty' },
      slots: { default: 'Event types are what people book.', actions: '<i data-act>New</i>' },
    })
    const root = w.get('[data-testid="et-empty"]')
    expect(root.get('h1').text()).toBe('Create your first event type')
    expect(root.text()).toContain('Event types are what people book.')
    expect(root.find('[data-act]').exists()).toBe(true)
    expect(root.get('.lucide-calendar-plus').element.parentElement?.getAttribute('aria-hidden')).toBe('true')
    w.unmount()
    w = mount(UiEmptyState, { props: { title: 'No webhooks yet', panel: false } })
    expect(w.find('h3').exists()).toBe(true)
    expect(w.classes()).not.toContain('border')
  })
})

describe('UiSeparator', () => {
  it('Reka Separator: role separator with its orientation, role none when decorative', () => {
    w = mount(UiSeparator, { props: { orientation: 'vertical' }, attrs: { 'data-testid': 'sep' } })
    const s = w.get('[data-testid="sep"]')
    expect(s.attributes('role')).toBe('separator')
    expect(s.attributes('aria-orientation')).toBe('vertical')
    expect(s.classes()).toContain('w-px')
    w.unmount()
    w = mount(UiSeparator, { props: { decorative: true } })
    expect(w.attributes('role')).toBe('none')
  })
})

describe('UiVisuallyHidden', () => {
  it('Reka VisuallyHidden: the words stay in the page, clipped off screen', () => {
    w = mount(UiVisuallyHidden, { slots: { default: 'Error:' }, attrs: { 'data-testid': 'vh' } })
    const el = w.get('[data-testid="vh"]')
    expect(el.element.tagName).toBe('SPAN')
    expect(el.text()).toBe('Error:')
    const style = (el.element as HTMLElement).style
    expect(style.position).toBe('absolute')
    expect(style.width).toBe('1px')
  })
})

describe('UiAvatar', () => {
  it('Reka Avatar: initials named as an image when there is no picture; hidden when decorative', async () => {
    w = mount(UiAvatar, { props: { name: 'Demo Host One', size: 'xl' }, attrs: { 'data-testid': 'av' } })
    await tick()
    const root = w.get('[data-testid="av"]')
    expect(root.attributes('data-size')).toBe('xl')
    const ini = root.get('[role="img"]')
    expect(ini.text()).toBe('DO')
    expect(ini.attributes('aria-label')).toBe('Demo Host One')
    w.unmount()
    w = mount(UiAvatar, { props: { name: 'Asha', src: '', decorative: true } })
    await tick()
    expect(w.text()).toBe('A')
    expect(w.find('[role="img"]').exists()).toBe(false)
    expect(w.get('span[aria-hidden="true"]').text()).toBe('A')
  })
  it('a picture that has not loaded leaves the initials after the delay; no name shows a person icon', async () => {
    w = mount(UiAvatar, { props: { name: 'Demo Host', src: '/files/never-loads.png' } })
    await tick(100)
    expect(w.text()).toBe('')
    await tick(600)
    expect(w.text()).toBe('DH')
    w.unmount()
    w = mount(UiAvatar, { props: { name: '' } })
    await tick()
    expect(w.find('.lucide-user').exists()).toBe(true)
  })
})
