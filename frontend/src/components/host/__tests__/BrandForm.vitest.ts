// @vitest-environment jsdom
import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import BrandForm, { isHex, typedHex, SWATCHES } from '../BrandForm.vue'

const data = () => ({ organisation_name: 'Demo Co', short_name: '', logo: '', logo_dark: '', favicon: '', primary_color: '#4361EE', accent_color: '#805DCA', email_footer_text: '' })

describe('colour input', () => {
  it('validates #RRGGBB only', () => {
    expect(isHex('#0F766E')).toBe(true)
    expect(isHex('#0f766e')).toBe(true)
    for (const bad of ['0F766E', '#0F76', '#GGGGGG', '#0F766E1', 'red', '']) expect(isHex(bad)).toBe(false)
  })
  it('typedHex keeps hash and digits', () => {
    expect(typedHex('0f76')).toBe('#0f76')
    expect(typedHex('#zz12ab99')).toBe('#12ab99')
  })
  it('uses swatches and a text field, never a native colour input', () => {
    const w = mount(BrandForm, { props: { modelValue: data() }, attachTo: document.body })
    expect(w.find('input[type=color]').exists()).toBe(false)
    expect(w.findAll('[role=radio]').length).toBe(SWATCHES.length * 2)
    w.unmount()
  })
  it('shows an error for an invalid hex and emits the typed value', async () => {
    const w = mount(BrandForm, { props: { modelValue: { ...data(), primary_color: '#12' } }, attachTo: document.body })
    expect(w.get('[data-testid=colour-primary_color]').text()).toContain('#RRGGBB')
    await w.get('[data-testid=hex-primary_color]').setValue('0f766e')
    const ev = w.emitted('update:modelValue')!
    expect((ev[ev.length - 1][0] as any).primary_color).toBe('#0F766E')
    w.unmount()
  })
  it('clicking a swatch sets the colour', async () => {
    const w = mount(BrandForm, { props: { modelValue: data() }, attachTo: document.body })
    const radios = w.get('[data-testid=colour-primary_color]').findAll('[role=radio]')
    await radios[2].trigger('click')
    const ev = w.emitted('update:modelValue')!
    expect((ev[ev.length - 1][0] as any).primary_color).toBe(SWATCHES[2])
    w.unmount()
  })
})
