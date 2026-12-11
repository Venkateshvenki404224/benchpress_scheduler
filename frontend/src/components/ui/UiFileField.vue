<script lang="ts">
// UiFileField: choose a file with a button (logo, dark logo, favicon, profile photo). The browser's own file picker
// needs a native <input type="file">: it is visually hidden, out of the Tab order and hidden from screen readers,
// and the UiButton opens it (recorded exception b, plan 40 D-07, README and exceptions.json).
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive (through UiButton); a hidden native input type=file driven by the button (exception b)
// APG: none (native file input); the button follows https://www.w3.org/WAI/ARIA/apg/patterns/button/
// Keyboard: Enter (on key down) or Space (on key up) on the button opens the file picker; Tab moves on.
//
//   <UiFileField :label="model.logo ? __('Replace') : __('Upload')" :loading="uploading === 'logo'"
//     :loading-text="__('Uploading')" :file-label="__('Logo file')" data-testid="choose-logo"
//     input-testid="file-logo" @select="(file) => upload('logo', file)">
//     <UiButton v-if="model.logo" :label="__('Remove')" data-testid="remove-logo" @click="clear('logo')" />
//   </UiFileField>
//
// The check: by default a PNG, JPG or GIF image (accept 'image/png,image/jpeg,image/gif') of at most 2 MB, with
//   the message "Choose a PNG, JPG or GIF image under 2 MB." (the same list, limit and words as BrandForm.vue and
//   ProfileForm.vue had). `accept`, `max-bytes` and `message` change it; `accept` takes MIME types, type/* and
//   .ext, as the native attribute does.
// The file: a file that passes emits `select(file, event)`; the event is the input's change event, so
//   `event.target.files[0]` is the same File (what the pages read before). A file that fails emits
//   `reject(file, reason)` with reason 'type' or 'size', and the message shows under the button (tied to it with
//   aria-describedby; it starts with a hidden "Error:"). The input is emptied after each choice, so the same file
//   can be chosen again. `error` (set by the screen, e.g. "Could not upload the image. Try again.") shows in the
//   same place and wins.
// Props: label (button text), fileLabel (the input's name), help, error, accept, maxBytes, message, loading,
//   loadingText, disabled, variant and size (UiButton's), inputTestid. data-testid and other attributes land on the
//   button. The default slot sits beside the button (e.g. a Remove button).
export const DEFAULT_ACCEPT = 'image/png,image/jpeg,image/gif'
export const DEFAULT_MAX_BYTES = 2 * 1024 * 1024

/** True when the file matches the accept list (MIME type, type/*, or .ext; 'image/jpeg' also takes 'image/jpg'). */
export function accepts(file: { name: string; type: string }, accept: string): boolean {
  const items = accept
    .split(',')
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean)
  if (!items.length) return true
  const type = (file.type || '').toLowerCase()
  const name = (file.name || '').toLowerCase()
  return items.some((a) => {
    if (a.startsWith('.')) return name.endsWith(a)
    if (a.endsWith('/*')) return type.startsWith(a.slice(0, -1))
    return type === a || (a === 'image/jpeg' && type === 'image/jpg')
  })
}
</script>

<script setup lang="ts">
import { computed, ref, useAttrs, useId } from 'vue'
import { __ } from '@/i18n'
import UiButton from './UiButton.vue'
import type { UiSize } from './types'

defineOptions({ name: 'UiFileField', inheritAttrs: false })

const props = withDefaults(
  defineProps<{
    label: string
    fileLabel?: string
    help?: string
    error?: string
    accept?: string
    maxBytes?: number
    message?: string
    loading?: boolean
    loadingText?: string
    disabled?: boolean
    variant?: string
    size?: UiSize
    icon?: string
    inputTestid?: string
  }>(),
  { accept: DEFAULT_ACCEPT, maxBytes: DEFAULT_MAX_BYTES, variant: 'secondary', icon: 'lucide-upload' },
)
const emit = defineEmits<{ select: [file: File, event: Event]; reject: [file: File, reason: 'type' | 'size'] }>()
const attrs = useAttrs()

const uid = useId()
const helpId = `ui-file-${uid}-help`
const errorId = `ui-file-${uid}-error`
const input = ref<HTMLInputElement | null>(null)
const rejected = ref('')
const shownError = computed(() => props.error || rejected.value)
const describedBy = computed(
  () => [attrs['aria-describedby'], props.help ? helpId : '', shownError.value ? errorId : ''].filter(Boolean).join(' ') || undefined,
)

// Opening: Enter on key down and Space on key up (as a native button does). Both keys' default is prevented, so
// the browser sends no click of its own; should one still come, it arrives in the same task as the key, and it is
// ignored until the next task, so the picker opens once. A real click later always opens it.
let fromKey = false
let spaceDown = false
function open() {
  if (props.disabled || props.loading) return
  input.value?.click()
}
function openFromKey() {
  fromKey = true
  setTimeout(() => (fromKey = false), 0)
  open()
}
function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter') {
    e.preventDefault()
    openFromKey()
  } else if (e.key === ' ') {
    e.preventDefault()
    spaceDown = true
  }
}
function onKeyup(e: KeyboardEvent) {
  if (e.key !== ' ' || !spaceDown) return
  e.preventDefault()
  spaceDown = false
  openFromKey()
}
function onClick() {
  if (fromKey) return
  open()
}

function onChange(e: Event) {
  const el = e.target as HTMLInputElement
  const file = el.files?.[0]
  if (!file) return
  if (!accepts(file, props.accept) || file.size > props.maxBytes) {
    rejected.value = props.message || __('Choose a PNG, JPG or GIF image under 2 MB.')
    emit('reject', file, accepts(file, props.accept) ? 'size' : 'type')
  } else {
    rejected.value = ''
    emit('select', file, e)
  }
  el.value = ''
}

const buttonAttrs = computed(() => {
  const { 'aria-describedby': _d, ...rest } = attrs
  return rest
})
</script>

<template>
  <div class="flex min-w-0 flex-col gap-1.5">
    <div class="flex flex-wrap items-center gap-2">
      <UiButton
        v-bind="buttonAttrs"
        :label="label"
        :variant="variant"
        :size="size"
        :icon="icon"
        :loading="loading"
        :loading-text="loadingText"
        :disabled="disabled"
        :aria-describedby="describedBy"
        @click="onClick"
        @keydown="onKeydown"
        @keyup="onKeyup"
      />
      <slot />
      <input
        ref="input"
        type="file"
        :accept="accept"
        :disabled="disabled"
        class="sr-only"
        tabindex="-1"
        aria-hidden="true"
        :aria-label="fileLabel || label"
        :data-testid="inputTestid"
        @change="onChange"
      />
    </div>
    <p v-if="help" :id="helpId" class="text-sm text-ink-2">{{ help }}</p>
    <p v-if="shownError" :id="errorId" class="text-sm font-medium text-danger" data-part="error">
      <span class="sr-only">{{ __('Error:') + ' ' }}</span>{{ shownError }}
    </p>
  </div>
</template>
