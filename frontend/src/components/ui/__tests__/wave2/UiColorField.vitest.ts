// @vitest-environment jsdom
// UiColorField (plan 40 T-13, D-19): swatches from design/swatches.json as a Reka radio group (the Branding swatch
// is a radio named by its hex value inside colour-<field>, as g23-story.spec.ts:71 clicks it), arrows move and pick,
// and a #RRGGBB field that keeps what was typed and explains a wrong value once it is left.
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import src from '../../UiColorField.vue?raw'
import swatches from '../../../../../../benchpress_scheduler/design/swatches.json'
import brandDefaults from '../../../../../../benchpress_scheduler/design/brand-defaults.json'
import UiColorField, { EXAMPLE_HEX, isHexColour, markOn, normaliseHex, paletteSwatches } from '../../UiColorField.vue'
import { tick } from '../wave0a/helpers'

const TEAL = swatches.branding.find((s) => s.key === 'teal')!.value
const key = (el: Element, k: string) => el.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true }))

function mountField(props: Record<string, unknown> = {}) {
  const w = mount(UiColorField, {
    attachTo: document.body,
    props: {
      modelValue: brandDefaults.primary_color,
      palette: 'branding' as const,
      field: 'primary_color',
      label: 'Brand colour',
      help: 'Buttons, the selected day and time, and links.',
      ...props,
      'onUpdate:modelValue': (v: string) => w.setProps({ modelValue: v }),
    },
  })
  return w
}
const last = (w: ReturnType<typeof mountField>) => w.emitted('update:modelValue')!.at(-1)![0]

function contrast(a: string, b: string) {
  const lum = (hex: string) => {
    const n = parseInt(hex.slice(1), 16)
    const lin = (c: number) => ((c /= 255) <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4))
    return 0.2126 * lin((n >> 16) & 255) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255)
  }
  const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p)
  return (x + 0.05) / (y + 0.05)
}

describe('UiColorField', () => {
  it('has the Reka and APG links in its header, no colour literal, and is no longer a stub', () => {
    expect(src).toContain('https://reka-ui.com/docs/components/radio-group')
    expect(src).toContain('https://www.w3.org/WAI/ARIA/apg/patterns/radio/')
    expect(src).toMatch(/from 'reka-ui'/)
    expect(src).not.toContain('STUB')
    expect(src).not.toMatch(/#[0-9A-Fa-f]{6}\b/)
  })

  it('Branding: every branding swatch is a radio named by its hex inside colour-<field>; the teal one is there', () => {
    const w = mountField()
    const group = w.get('[data-testid="colour-primary_color"]')
    const radios = group.findAll('[role="radio"]')
    expect(radios.map((r) => r.attributes('aria-label'))).toEqual(swatches.branding.map((s) => s.value))
    expect(group.find(`[role="radio"][aria-label="${TEAL}"]`).exists()).toBe(true)
    const rg = group.get('[role="radiogroup"]')
    expect(rg.attributes('aria-labelledby')).toBe(group.get('span').attributes('id'))
    expect(group.get('span').text()).toBe('Brand colour')
    expect(w.get('[data-testid="hex-primary_color"]').element.tagName).toBe('INPUT')
    w.unmount()
  })

  it('Event types: swatches come from the event_type palette and are named by their label', () => {
    const w = mount(UiColorField, { props: { modelValue: '', palette: 'event_type' as const, label: 'Colour', hexTestid: 'color-hex' }, attrs: { 'data-testid': 'color-swatches' } })
    const names = w.get('[data-testid="color-swatches"]').findAll('[role="radio"]').map((r) => r.attributes('aria-label'))
    expect(names).toEqual(swatches.event_type.map((s) => s.label))
    expect(names).toContain('Teal')
    expect(w.find('[data-testid="color-hex"]').exists()).toBe(true)
    expect(paletteSwatches('event_type').length).toBe(swatches.event_type.length)
  })

  it('a click picks the swatch: the model and the hex field follow, and the picked one is checked with a mark', async () => {
    const w = mountField()
    await w.get(`[aria-label="${TEAL}"]`).trigger('click')
    await tick()
    expect(last(w)).toBe(TEAL)
    expect((w.get('[data-testid="hex-primary_color"]').element as HTMLInputElement).value).toBe(TEAL)
    const teal = w.get(`[aria-label="${TEAL}"]`)
    expect(teal.attributes('aria-checked')).toBe('true')
    expect(teal.find('.lucide-check').exists()).toBe(true) // not colour alone: a ring and a check mark
    w.unmount()
  })

  it('arrows move between the swatches and pick, wrapping at the ends; one Tab stop', async () => {
    const w = mountField({ modelValue: swatches.branding[0].value })
    await tick(50)
    const radios = () => w.findAll('[role="radio"]')
    // One Tab stop for the whole group (Reka's roving focus: the group root until a radio has had focus).
    expect(w.findAll('[role="radiogroup"], [role="radio"]').filter((r) => r.attributes('tabindex') === '0').length).toBe(1)
    ;(radios()[0].element as HTMLElement).focus()
    key(radios()[0].element, 'ArrowRight')
    await tick(100)
    expect(document.activeElement).toBe(radios()[1].element)
    expect(last(w)).toBe(swatches.branding[1].value)
    key(document.activeElement!, 'ArrowLeft')
    await tick(100)
    expect(document.activeElement).toBe(radios()[0].element)
    key(document.activeElement!, 'ArrowLeft') // from the first back to the last
    await tick(100)
    expect(document.activeElement).toBe(radios().at(-1)!.element)
    expect(last(w)).toBe(swatches.branding.at(-1)!.value)
    w.unmount()
  })

  it('typing sends # and the hex digits in upper case; a swatch value picks the swatch', async () => {
    const w = mountField()
    const hex = w.get('[data-testid="hex-primary_color"]')
    await hex.setValue('0f766e')
    expect(last(w)).toBe(TEAL)
    expect(w.get(`[aria-label="${TEAL}"]`).attributes('aria-checked')).toBe('true')
    await hex.setValue('red') // not a colour code: the screen sees what was typed and blocks its save
    expect(last(w)).toBe('#ED')
    expect((hex.element as HTMLInputElement).value).toBe('red')
    expect(w.findAll('[aria-checked="true"]').length).toBe(0)
    await hex.setValue('')
    expect(last(w)).toBe('')
    expect(normaliseHex('#7c3aed')).toBe('#7C3AED')
    expect(isHexColour('#7c3aed')).toBe(true)
    expect(isHexColour('#12')).toBe(false)
    w.unmount()
  })

  it('a wrong value is explained once the field is left (not while typing), tied to the field; the typed text stays', async () => {
    const w = mountField({ required: true })
    const hex = w.get('[data-testid="hex-primary_color"]')
    await hex.setValue('#12')
    const msg = `Enter a colour as #RRGGBB, for example ${EXAMPLE_HEX}.`
    expect(w.text()).not.toContain(msg)
    await hex.trigger('blur')
    expect(w.text()).toContain(msg)
    expect(EXAMPLE_HEX).toBe(brandDefaults.primary_color)
    const err = w.get('[data-testid="hex-primary_color-error"]')
    expect(hex.attributes('aria-invalid')).toBe('true')
    expect(hex.attributes('aria-describedby')).toContain(err.attributes('id'))
    expect((hex.element as HTMLInputElement).value).toBe('#12')
    await hex.setValue('#0f766e')
    await hex.trigger('blur')
    expect(w.text()).not.toContain(msg)
    expect((hex.element as HTMLInputElement).value).toBe(TEAL)
    await w.setProps({ error: 'The server says no.' })
    expect(w.text()).toContain('The server says no.')
    w.unmount()
  })

  it('the check mark on every swatch has at least 3:1 contrast (WCAG 1.4.11)', () => {
    for (const s of [...swatches.branding, ...swatches.event_type]) {
      expect(contrast(markOn(s.value), s.value)).toBeGreaterThanOrEqual(3)
    }
  })
})
