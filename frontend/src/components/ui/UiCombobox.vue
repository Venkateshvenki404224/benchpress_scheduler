<script setup lang="ts">
// Searchable select on reka-ui's Combobox parts (design notes §6.2). Typing filters, ArrowDown opens, Enter picks,
// Escape closes and restores the selected label. At most `maxItems` rows render at once (default 80), so a 400-name
// IANA list stays instant; a last disabled row says "Keep typing to narrow the list".
//   <UiCombobox v-model="zone" :options="zones" label="Time zone" :filter="zoneFilter" />
// Attributes (data-testid, aria-*) land on the <input>.
import { computed, ref, useId, watch } from 'vue'
import {
  ComboboxAnchor,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxGroup,
  ComboboxInput,
  ComboboxItem,
  ComboboxItemIndicator,
  ComboboxLabel,
  ComboboxPortal,
  ComboboxRoot,
  ComboboxTrigger,
  ComboboxViewport,
} from 'reka-ui'

type Value = string | number
export interface UiComboOption {
  label: string
  value: Value
  group?: string
  disabled?: boolean
  hint?: string
  /** Extra words the search matches but the list does not show (a country for a time zone). */
  keywords?: string
}

defineOptions({ inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    modelValue?: Value | null
    options: UiComboOption[]
    label?: string
    placeholder?: string
    emptyText?: string
    clearable?: boolean
    size?: 'sm' | 'md' | 'lg'
    disabled?: boolean
    error?: string
    help?: string
    id?: string
    maxItems?: number
    filter?: (option: UiComboOption, query: string) => boolean
  }>(),
  { modelValue: null, maxItems: 80, size: 'md' },
)
const emit = defineEmits<{ 'update:modelValue': [Value | null]; search: [string] }>()

const auto = useId()
const inputId = computed(() => props.id || 'ui-cb-' + auto)
const describedBy = computed(
  () => [props.error ? inputId.value + '-err' : '', props.help && !props.error ? inputId.value + '-help' : ''].filter(Boolean).join(' ') || undefined,
)

const labelFor = (v: Value | null | undefined) => props.options.find((o) => o.value === v)?.label ?? ''
const open = ref(false)
const query = ref(labelFor(props.modelValue))
// While the user has not typed since opening, show everything (the input holds the selected label, not a query).
const typed = ref(false)

watch(
  () => [props.modelValue, props.options] as const,
  () => {
    if (!open.value) query.value = labelFor(props.modelValue)
  },
)
watch(open, (o) => {
  if (!o) {
    typed.value = false
    query.value = labelFor(props.modelValue)
  }
})
function onQuery(q: string) {
  query.value = q
  typed.value = q !== labelFor(props.modelValue)
  emit('search', q)
}

const defaultFilter = (o: UiComboOption, q: string) =>
  [o.label, o.hint, o.keywords, typeof o.value === 'string' ? o.value.replace(/_/g, ' ') : ''].some((t) => !!t && t.toLowerCase().includes(q.replace(/_/g, ' ')))
const matches = computed(() => {
  const q = typed.value ? query.value.trim().toLowerCase() : ''
  if (!q) return props.options
  const f = props.filter ?? defaultFilter
  return props.options.filter((o) => f(o, q))
})
const shown = computed(() => matches.value.slice(0, props.maxItems))
const more = computed(() => matches.value.length - shown.value.length)
const groups = computed(() => {
  const out: { name: string; items: UiComboOption[] }[] = []
  for (const o of shown.value) {
    const name = o.group ?? ''
    let g = out.find((x) => x.name === name)
    if (!g) out.push((g = { name, items: [] }))
    g.items.push(o)
  }
  return out
})

// Focus selects the current label so the first keystroke replaces it instead of appending (Asia/CalcuttParis).
let justFocused = false
function onFocus(e: FocusEvent) {
  justFocused = true
  ;(e.target as HTMLInputElement).select()
}
function onMouseUp(e: MouseEvent) {
  if (justFocused) e.preventDefault() // keep the selection after the click that focused the field
  justFocused = false
}
function onPick(v: unknown) {
  emit('update:modelValue', v === undefined || v === null || v === '' ? null : (v as Value))
}
function clear() {
  emit('update:modelValue', null)
  query.value = ''
}
</script>

<template>
  <div :class="error ? 'has-error' : ''">
    <label v-if="label" :for="inputId" class="form-label">{{ label }}</label>
    <ComboboxRoot
      v-model:open="open"
      :model-value="modelValue ?? undefined"
      :ignore-filter="true"
      :disabled="disabled"
      @update:model-value="onPick"
    >
      <ComboboxAnchor class="relative block">
        <ComboboxInput
          :id="inputId"
          v-bind="$attrs"
          :placeholder="placeholder ?? __('Search')"
          :model-value="query"
          :display-value="(v: any) => labelFor(v)"
          @update:model-value="onQuery"
          @focus="onFocus"
          @mouseup="onMouseUp"
          class="form-input pr-11 disabled:cursor-not-allowed disabled:bg-subtle disabled:text-ink-disabled"
          :class="[size === 'lg' ? 'form-input-lg min-h-11' : size === 'sm' ? 'form-input-sm max-lg:min-h-11' : 'min-h-11', error ? 'border-danger-solid bg-danger-bg/60' : '']"
          :aria-invalid="error ? 'true' : undefined"
          :aria-describedby="describedBy"
          :aria-label="label ? undefined : ($attrs['aria-label'] as string | undefined)"
        />
        <button
          v-if="clearable && modelValue != null && !disabled"
          type="button"
          class="absolute right-11 top-1/2 flex size-8 -translate-y-1/2 items-center justify-center rounded text-ink-muted hover:text-ink"
          :aria-label="__('Clear')"
          @click="clear"
        >
          <span class="lucide-x size-4" aria-hidden="true"></span>
        </button>
        <ComboboxTrigger
          v-if="!disabled"
          class="absolute right-0 top-0 flex h-full min-h-11 w-11 items-center justify-center text-ink-muted hover:text-ink"
          :aria-label="__('Show options')"
          tabindex="-1"
        >
          <span class="lucide-chevron-down size-4" aria-hidden="true"></span>
        </ComboboxTrigger>
      </ComboboxAnchor>
      <ComboboxPortal>
        <ComboboxContent
          position="popper"
          :side-offset="4"
          :collision-padding="8"
          class="z-[58] w-[var(--reka-combobox-trigger-width)] min-w-[12rem] max-w-[calc(100vw-1rem)] overflow-hidden rounded-md border border-line bg-surface py-2 text-ink shadow-bc-raised motion-safe:animate-bc-in dark:bg-[#1b2e4b]"
        >
          <ComboboxViewport class="max-h-[min(320px,var(--reka-combobox-content-available-height))] overflow-auto">
            <ComboboxEmpty class="px-3 py-3 text-sm text-ink-muted">
              <slot name="empty">{{ emptyText ?? __('No match') }}</slot>
            </ComboboxEmpty>
            <ComboboxGroup v-for="g in groups" :key="g.name">
              <ComboboxLabel v-if="g.name" class="dropdown-label">{{ g.name }}</ComboboxLabel>
              <ComboboxItem
                v-for="o in g.items"
                :key="String(o.value)"
                :value="o.value"
                :disabled="o.disabled"
                class="dropdown-item min-h-11 data-[highlighted]:bg-primary/10 data-[highlighted]:text-primary data-[disabled]:cursor-not-allowed data-[disabled]:text-ink-disabled lg:min-h-9"
                :class="size === 'sm' ? 'lg:min-h-9' : ''"
              >
                <slot name="option" :option="o" :selected="o.value === modelValue">
                  <!-- The label is never cut: on a narrow list (a phone) it wraps, and the hint drops below it. -->
                  <span class="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-2" data-testid="combo-option">
                    <span class="min-w-0 max-w-full break-words [overflow-wrap:anywhere]" data-testid="combo-option-label">{{ o.label }}</span>
                    <span v-if="o.hint" class="ml-auto min-w-0 max-w-full truncate text-xs font-normal text-ink-muted">{{ o.hint }}</span>
                  </span>
                </slot>
                <ComboboxItemIndicator class="shrink-0 text-primary"
                  ><span class="lucide-check size-4" aria-hidden="true"></span
                ></ComboboxItemIndicator>
              </ComboboxItem>
            </ComboboxGroup>
            <p v-if="more > 0" class="px-4 py-2 text-xs text-ink-muted" aria-disabled="true">{{ __('Keep typing to narrow the list') }}</p>
          </ComboboxViewport>
        </ComboboxContent>
      </ComboboxPortal>
    </ComboboxRoot>
    <p v-if="error" :id="inputId + '-err'" class="form-error">{{ error }}</p>
    <p v-else-if="help" :id="inputId + '-help'" class="form-help">{{ help }}</p>
  </div>
</template>
