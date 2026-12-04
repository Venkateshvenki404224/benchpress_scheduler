<script setup lang="ts">
// Vristo button (components.md §2): <button class="btn btn-primary">. Use the classes directly on a native
// <button> where that is simpler; this component exists for the loading state and as a drop-in for frappe-ui's
// <Button> (same props: label, variant, size, loading, loadingText, disabled), so a screen swaps the import only.
//   <UiButton variant="primary" label="Save" :loading="saving" kbd="Ctrl+S" @click="save" />
// variant: primary (frappe-ui "solid" maps here) | outline | outline-primary | outline-danger | subtle | ghost |
//          danger | success | secondary | link.   Attributes (data-testid, aria-*, class) land on the <button>.
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    label?: string
    variant?: string
    size?: 'sm' | 'md' | 'lg'
    loading?: boolean
    loadingText?: string
    disabled?: boolean
    icon?: string
    iconRight?: string
    kbd?: string
    type?: 'button' | 'submit' | 'reset'
  }>(),
  { variant: 'subtle', size: 'md', type: 'button' },
)

const VARIANTS: Record<string, string> = {
  primary: 'btn-primary',
  solid: 'btn-primary',
  secondary: 'btn-secondary',
  outline: 'btn-outline',
  'outline-primary': 'btn-outline-primary',
  'outline-danger': 'btn-outline-danger',
  subtle: 'btn-subtle',
  ghost: 'btn-ghost',
  danger: 'btn-danger',
  success: 'btn-success',
  link: 'btn-link',
}
const cls = computed(() => [
  'btn',
  VARIANTS[props.variant] || 'btn-subtle',
  props.size === 'sm' ? 'btn-sm' : props.size === 'lg' ? 'btn-lg' : '',
])
const text = computed(() => (props.loading && props.loadingText ? props.loadingText : props.label))
</script>

<template>
  <button :type="type" :class="cls" :disabled="disabled || loading" :aria-busy="loading || undefined">
    <span v-if="loading" class="lucide-loader-circle size-4 shrink-0 animate-spin" aria-hidden="true"></span>
    <span v-else-if="icon" class="size-4 shrink-0" :class="icon" aria-hidden="true"></span>
    <slot>{{ text }}</slot>
    <span v-if="iconRight" class="size-4 shrink-0" :class="iconRight" aria-hidden="true"></span>
    <kbd v-if="kbd" class="btn-kbd">{{ kbd }}</kbd>
  </button>
</template>
