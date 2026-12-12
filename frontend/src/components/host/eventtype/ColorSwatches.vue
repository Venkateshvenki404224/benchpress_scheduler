<script setup lang="ts">
// The event type colour (44-ux-spec.md section 6.2, Details tab): a thin use of UiColorField with the event type
// palette from design/swatches.json. The swatches are radios named by their label ("Teal", "Orange"), the hex field
// takes #RRGGBB. It keeps the editor's own words for a colour that is not #RRGGBB, and the test ids color-swatches
// (the group), color-hex (the field) and color-dot (the colour chip, the dot at aed3158; plan 8.2.4).
import { computed, ref, watch } from 'vue'
import { UiColorField } from '@/components/ui'
import { HEX_RE, colourMessage } from './model'

const props = defineProps<{ modelValue: string; error?: string }>()
const emit = defineEmits<{ 'update:modelValue': [string] }>()

// What the field last sent; it starts as the colour the form holds and follows the form when that changes.
const typed = ref(props.modelValue)
watch(
  () => props.modelValue,
  (v) => (typed.value = v),
)
function onChange(v: string) {
  typed.value = v
  emit('update:modelValue', v)
}
const shown = computed(() => props.error || (HEX_RE.test(typed.value || '') ? '' : colourMessage()))
</script>

<template>
  <UiColorField
    :model-value="typed"
    palette="event_type"
    :label="__('Colour')"
    :help="__('Marks this event type in your lists.')"
    :error="shown || undefined"
    name="color"
    data-testid="color-swatches"
    hex-testid="color-hex"
    chip-testid="color-dot"
    @update:model-value="onChange"
  />
</template>
