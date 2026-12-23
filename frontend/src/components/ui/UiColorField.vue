<script lang="ts">
// UiColorField: pick a colour from the workspace swatches, or type one as #RRGGBB. Never a native colour input.
// Reka: https://reka-ui.com/docs/components/radio-group
//   parts: RadioGroup (RadioGroupRoot, RadioGroupItem, RadioGroupIndicator) for the swatches; the hex field is a
//   UiInput (Field, FieldControl). Not Reka's ColorField and ColorSwatchPicker
//   (https://reka-ui.com/docs/components/color-field), on purpose: ColorSwatchPicker is a listbox, but the swatches
//   are a single choice that the first demo story clicks as a radio named by the teal hex value (plan 40 D-19,
//   qa/e2e/tests/g23-story.spec.ts:71); and ColorField throws away a value it cannot parse when the field is left
//   (reka-ui 2.12.0 ColorFieldRoot.js:141-142) and accepts colour names such as "red", where forms must keep what
//   was typed and Branding must reject anything but #RRGGBB (t36-real.spec.ts:25).
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/radio/
// Keyboard: Tab enters the swatches on the picked one (or the first); arrows move and pick, wrapping at the ends;
//   Tab moves on to the hex field, which takes #RRGGBB (the # is optional while typing).
//
//   <UiColorField v-model="form.primary_color" palette="branding" field="primary_color" :label="__('Brand colour')"
//     :help="__('Buttons, the selected day and time, and links.')" :error="errors.primary_color" required />
//     -> data-testid colour-primary_color on the group, hex-primary_color on the hex field
//   <UiColorField v-model="form.color" palette="event_type" :label="__('Colour')" data-testid="color-swatches"
//     hex-testid="color-hex" :error="errors.color" />
//
// palette: a key of app/benchpress_scheduler/design/swatches.json ('branding' or 'event_type'). A swatch's
//   accessible name is its hex value on 'branding' (the saved value is what the admin sees in the hex field) and its
//   label through __() on 'event_type' ('Teal'); `name-by` overrides.
// Value: update:modelValue sends '#' and the typed hex digits in upper case on every change, so the screen's own
//   check (and its preview) sees exactly what was typed; an empty field sends ''. A swatch sends its value. A value
//   that is not a swatch picks none.
// Messages: `error` (set by the screen) wins. Otherwise "Enter a colour as #RRGGBB, for example <default colour>."
//   when the field holds something that is not #RRGGBB, or `required` and empty: inside a UiForm when UiForm checks,
//   on its own once the hex field has been left.
// Attributes: data-testid goes on the group root (or `field` gives colour-<field>); `hex-testid` (or hex-<field>)
//   on the hex input; `chip-testid` on the colour chip beside it. Other attributes land on the root.
import swatchData from '../../../../benchpress_scheduler/design/swatches.json'
import brandDefaults from '../../../../benchpress_scheduler/design/brand-defaults.json'

export interface UiSwatch {
  key: string
  value: string
  label: string
}
export type UiPalette = 'branding' | 'event_type'

const HEX = /^#[0-9A-Fa-f]{6}$/

/** True for exactly #RRGGBB. */
export function isHexColour(v: unknown): boolean {
  return HEX.test(String(v ?? '').trim())
}
/** What the field sends for typed text: '#' + up to six hex digits, upper case; '' when no digit was typed. */
export function normaliseHex(v: unknown): string {
  const d = String(v ?? '').replace(/[^0-9a-fA-F]/g, '').slice(0, 6).toUpperCase()
  return d ? '#' + d : ''
}
/** The swatches of one palette, as swatches.json lists them. */
export function paletteSwatches(palette: UiPalette): UiSwatch[] {
  return ((swatchData as unknown as Record<string, UiSwatch[]>)[palette] || []).map((s) => ({ ...s }))
}

// The check mark on a picked swatch takes the light paper or the ink colour of light mode, whichever has the
// higher contrast on the swatch (the swatch colour is the same in both modes). Values come from brand-defaults.json.
const LIGHT = (brandDefaults as { surfaces: { light: Record<string, string> } }).surfaces.light
function luminance(hex: string): number {
  const n = parseInt(hex.slice(1), 16)
  const lin = (c: number) => ((c /= 255) <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4))
  return 0.2126 * lin((n >> 16) & 255) + 0.7152 * lin((n >> 8) & 255) + 0.0722 * lin(n & 255)
}
export function markOn(hex: string): string {
  if (!isHexColour(hex)) return LIGHT.ink
  const L = luminance(hex)
  const vs = (c: string) => {
    const a = luminance(c)
    return (Math.max(a, L) + 0.05) / (Math.min(a, L) + 0.05)
  }
  return vs(LIGHT['paper-2']) >= vs(LIGHT.ink) ? LIGHT['paper-2'] : LIGHT.ink
}
/** The example colour in the format message: the default tenant colour. */
export const EXAMPLE_HEX: string = (brandDefaults as { primary_color: string }).primary_color
</script>

<script setup lang="ts">
import { computed, inject, ref, useAttrs, useId, watch } from 'vue'
import { RadioGroupIndicator, RadioGroupItem, RadioGroupRoot } from 'reka-ui'
import { __ } from '@/i18n'
import UiInput from './UiInput.vue'
import { UI_FORM_KEY } from './UiForm.vue'

defineOptions({ name: 'UiColorField', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    modelValue?: string | null
    palette?: UiPalette
    label?: string
    help?: string
    error?: string
    /** Gives data-testid colour-<field> to the group and hex-<field> to the hex input. */
    field?: string
    hexTestid?: string
    /** data-testid for the colour chip beside the hex field (the event type editor keeps its old "color-dot"). */
    chipTestid?: string
    /** The hex field's label (visually hidden). Default: "<label> (#RRGGBB)". */
    hexLabel?: string
    nameBy?: 'value' | 'label'
    required?: boolean
    disabled?: boolean
    name?: string
  }>(),
  { modelValue: '', palette: 'branding' },
)
const emit = defineEmits<{ 'update:modelValue': [string] }>()
const attrs = useAttrs()
const inForm = !!inject(UI_FORM_KEY, null)

const uid = useId()
const labelId = `ui-colour-${uid}-label`
const helpId = `ui-colour-${uid}-help`

// swatches.json is data, which Frappe's extractor does not read: each label is marked here. In setup, not at module
// level: a call at module level would keep this component in every chunk that imports the kit.
const SWATCH_NAMES: Record<string, string> = {
  Default: __('Default'),
  Indigo: __('Indigo'),
  Purple: __('Purple'),
  Teal: __('Teal'),
  Green: __('Green'),
  Blue: __('Blue'),
  Amber: __('Amber'),
  Red: __('Red'),
  Pink: __('Pink'),
  Slate: __('Slate'),
  Orange: __('Orange'),
}
const swatches = computed(() => paletteSwatches(props.palette))
const byValue = computed(() => (props.nameBy ? props.nameBy === 'value' : props.palette === 'branding'))
const swatchName = (s: UiSwatch) => (byValue.value ? s.value : SWATCH_NAMES[s.label] || s.label)
const picked = computed(() => {
  const up = String(props.modelValue || '').toUpperCase()
  return swatches.value.find((s) => s.value.toUpperCase() === up)?.value
})

// The hex field shows what was typed; it follows the model when the model changes from outside (a swatch, a load).
const text = ref(String(props.modelValue || ''))
watch(
  () => props.modelValue,
  (v) => {
    if (normaliseHex(text.value) !== String(v || '')) text.value = String(v || '')
  },
)
function onType(v: string) {
  text.value = v.trim().slice(0, 7)
  const next = normaliseHex(text.value)
  if (next !== String(props.modelValue || '')) emit('update:modelValue', next)
}
function onPick(v: unknown) {
  if (typeof v !== 'string' || !v) return
  text.value = v
  emit('update:modelValue', v)
}

const formatMessage = () => __('Enter a colour as #RRGGBB, for example {0}.', [EXAMPLE_HEX])
function check(v: string): string {
  if (!v.trim()) return props.required ? formatMessage() : ''
  return isHexColour(v) ? '' : formatMessage()
}
const validate = (v: unknown) => check(String(v ?? '')) || null
const left = ref(false)
function onLeave() {
  left.value = true
  if (isHexColour(text.value)) text.value = text.value.toUpperCase()
}
const ownError = computed(() => (inForm || !left.value ? '' : check(text.value)))
const shownError = computed(() => props.error || ownError.value || undefined)

const rootTestid = computed(() => (attrs['data-testid'] as string | undefined) ?? (props.field ? `colour-${props.field}` : undefined))
const hexId = computed(() => props.hexTestid ?? (props.field ? `hex-${props.field}` : undefined))
const rootAttrs = computed(() => {
  const { 'data-testid': _t, ...rest } = attrs
  return rest
})
const chip = computed(() => (isHexColour(text.value) ? text.value : isHexColour(props.modelValue) ? String(props.modelValue) : ''))
</script>

<template>
  <div v-bind="rootAttrs" class="flex min-w-0 flex-col gap-2" :data-testid="rootTestid">
    <span v-if="label" :id="labelId" class="text-sm font-medium text-ink">{{ label }}</span>
    <RadioGroupRoot
      :model-value="picked"
      :disabled="disabled"
      orientation="horizontal"
      loop
      :aria-labelledby="label ? labelId : undefined"
      :aria-label="label ? undefined : __('Colour')"
      :aria-describedby="help ? helpId : undefined"
      class="flex flex-row flex-wrap gap-1"
      @update:model-value="onPick"
    >
      <RadioGroupItem
        v-for="s in swatches"
        :key="s.key"
        :value="s.value"
        :aria-label="swatchName(s)"
        :data-swatch="s.key"
        class="group flex size-9 shrink-0 cursor-pointer items-center justify-center rounded-full focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus data-[disabled]:cursor-not-allowed data-[disabled]:opacity-60 [@media(pointer:coarse)]:size-11"
      >
        <span
          class="flex size-7 items-center justify-center rounded-full border border-edge transition-shadow duration-micro group-data-[state=checked]:ring-2 group-data-[state=checked]:ring-ink group-data-[state=checked]:ring-offset-2 group-data-[state=checked]:ring-offset-paper-2"
          :style="{ backgroundColor: s.value, color: markOn(s.value) }"
        >
          <RadioGroupIndicator><span class="lucide-check size-4" aria-hidden="true"></span></RadioGroupIndicator>
        </span>
      </RadioGroupItem>
    </RadioGroupRoot>
    <p v-if="help" :id="helpId" class="text-sm text-ink-2">{{ help }}</p>
    <div class="flex items-start gap-2">
      <span
        class="mt-1 size-7 shrink-0 rounded-control border border-edge"
        :class="chip ? '' : 'border-dashed'"
        :style="chip ? { backgroundColor: chip } : undefined"
        aria-hidden="true"
        data-part="chip"
        :data-testid="chipTestid"
      ></span>
      <UiInput
        class="w-40 tabular-nums"
        :model-value="text"
        :label="hexLabel || (label || __('Colour')) + ' (#RRGGBB)'"
        hide-label
        :error="shownError"
        :validate="validate"
        :required="required"
        :name="name"
        :disabled="disabled"
        :placeholder="EXAMPLE_HEX"
        maxlength="7"
        autocomplete="off"
        autocapitalize="characters"
        spellcheck="false"
        :data-testid="hexId"
        @update:model-value="onType"
        @blur="onLeave"
      />
    </div>
  </div>
</template>
