<script setup lang="ts">
// Colour picker: eight swatches (UiRadioGroup, reka-ui) plus a #RRGGBB text field. No native colour input.
// A typed colour that is not a swatch selects none and shows only the hex. Invalid hex shows the error and leaves
// the model on the last good colour.
import { __ } from '@/i18n'
import { computed, ref, watch } from 'vue'
import { UiInput, UiRadioGroup } from '@/components/ui'
import { HEX_RE, SWATCHES } from './model'

const props = defineProps<{ modelValue: string; error?: string }>()
const emit = defineEmits<{ 'update:modelValue': [string] }>()

const text = ref(props.modelValue)
watch(() => props.modelValue, (v) => { if (HEX_RE.test(text.value) ? text.value.toUpperCase() !== v.toUpperCase() : true) text.value = v })
const typedError = computed(() => (HEX_RE.test(text.value) ? '' : __('Enter a colour like #4361EE.')))
const options = computed(() => SWATCHES.map((s) => ({ value: s.value, label: __(s.label) })))
const selected = computed(() => (SWATCHES.some((s) => s.value.toUpperCase() === props.modelValue.toUpperCase()) ? props.modelValue.toUpperCase() : null))

function onType(v: string) {
  let t = v.trim()
  if (t && !t.startsWith('#')) t = '#' + t
  text.value = t.slice(0, 7)
  if (HEX_RE.test(text.value)) emit('update:modelValue', text.value.toUpperCase())
}
function pick(v: string) {
  text.value = v
  emit('update:modelValue', v)
}
</script>

<template>
  <div data-testid="color-swatches">
    <p id="et-color-label" class="form-label">{{ __('Colour') }}</p>
    <UiRadioGroup :model-value="selected" :options="options" variant="swatches" :aria-label="__('Colour')" @update:model-value="pick" />
    <div class="mt-1 flex items-center gap-3">
      <div class="color-field relative">
        <span class="pointer-events-none absolute left-3 top-[1.1rem] z-10 size-4 -translate-y-1/2 rounded-full border border-black/10" :style="{ backgroundColor: HEX_RE.test(text) ? text : modelValue }" aria-hidden="true" data-testid="color-dot"></span>
      <UiInput
        :model-value="text"
        :label="__('Colour code')"
        hide-label
        maxlength="7"
        autocomplete="off"
        spellcheck="false"
        class="w-40"
        data-testid="color-hex"
        :error="error || (text !== modelValue ? typedError : '')"
        @update:model-value="onType"
      />
      </div>
    </div>
  </div>
</template>

<style>
.color-field input { padding-left: 2.25rem; }
</style>
