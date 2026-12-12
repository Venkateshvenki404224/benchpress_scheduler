<script setup lang="ts">
// UiCombobox: a searchable list (time zones, people). Typing filters; at most `maxItems` rows render at once (default
// 80), so a 400-name IANA list stays instant, and a last line says "Keep typing to narrow the list".
// Reka: https://reka-ui.com/docs/components/combobox
//   parts: Combobox (ComboboxRoot, ComboboxAnchor, ComboboxInput, ComboboxTrigger, ComboboxPortal, ComboboxContent
//   position popper, ComboboxViewport, ComboboxEmpty, ComboboxGroup, ComboboxLabel, ComboboxItem,
//   ComboboxItemIndicator); the Clear button is a UiButton.
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/combobox/ (list autocomplete, manual selection)
// Keyboard: Typing filters and opens the list; Down and Up move; Home and End move in the text; Enter picks; Escape
//   closes the list and puts the chosen label back. The chevron is not a Tab stop (tabindex -1).
//
//   <UiCombobox v-model="zone" :options="zones" :label="__('Time zone')" :filter="zoneFilter" data-testid="zone-search" />
//
// Props kept: modelValue, options ({label, value, group, disabled, hint, keywords}), label, placeholder, emptyText,
//   clearable, size, disabled, error, help, id, maxItems, filter. Emits update:modelValue and search (the query).
//   Slots: `option` ({option, selected}), `empty`. openOnClick (default false; added by A-05 fe1, assignment rules): a
//   click in the field opens the full list, for a short "Add a host" picker (Reka ComboboxRoot open-on-click).
// size: sm 32 px | md 36 px (host default) | lg 40 px | touch 44 px with 16 px text (guest default); a coarse pointer
//   gets 44 px. The list opens below (or above), 8 px from the viewport edge.
// Attributes (data-testid, aria-*, class) land on the <input>; the error line gets "<data-testid>-error".
import { computed, ref, useAttrs, useId, watch } from 'vue'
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
import { boot } from '@/boot'
import UiButton from './UiButton.vue'
import { trackOpenPopup } from './trackOpenPopup'
import type { UiSize } from './types'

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

defineOptions({ name: 'UiCombobox', inheritAttrs: false })
const props = withDefaults(
  defineProps<{
    modelValue?: Value | null
    options: UiComboOption[]
    label?: string
    placeholder?: string
    emptyText?: string
    clearable?: boolean
    size?: UiSize
    disabled?: boolean
    error?: string
    help?: string
    id?: string
    maxItems?: number
    filter?: (option: UiComboOption, query: string) => boolean
    openOnClick?: boolean
  }>(),
  { modelValue: null, maxItems: 80, size: undefined },
)
const emit = defineEmits<{ 'update:modelValue': [Value | null]; search: [string] }>()

const attrs = useAttrs()
const testid = computed(() => attrs['data-testid'] as string | undefined)
const sz = computed<UiSize>(() => props.size || (boot.kind === 'guest' ? 'touch' : 'md'))
const auto = useId()
const inputId = computed(() => props.id || 'ui-cb-' + auto)
// T56-26: "Keep typing to narrow the list" is told with the field (aria-describedby), not inside the listbox: a
// listbox may own only options and groups (https://www.w3.org/TR/wai-aria-1.2/#listbox; axe aria-required-children).
const describedBy = computed(
  () =>
    [props.error ? inputId.value + '-err' : '', props.help && !props.error ? inputId.value + '-help' : '', open.value && more.value > 0 ? inputId.value + '-more' : '']
      .filter(Boolean)
      .join(' ') || undefined,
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

const content = ref()
trackOpenPopup(() => open.value, () => content.value)

const HEIGHT: Record<UiSize, string> = {
  sm: 'min-h-8 text-sm',
  md: 'min-h-9 text-sm',
  lg: 'min-h-10 text-sm',
  touch: 'min-h-11 text-md',
}
const ITEM: Record<UiSize, string> = { sm: 'min-h-8', md: 'min-h-8', lg: 'min-h-9', touch: 'min-h-11' }
</script>

<template>
  <div class="flex min-w-0 flex-col gap-1.5" :data-invalid="error ? '' : undefined">
    <label v-if="label" :for="inputId" class="text-sm font-medium text-ink">{{ label }}</label>
    <ComboboxRoot
      v-model:open="open"
      :model-value="modelValue ?? undefined"
      :ignore-filter="true"
      :open-on-click="openOnClick"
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
          :data-size="sz"
          class="block w-full min-w-0 rounded-control border border-edge bg-paper-2 py-1.5 ps-3 text-ink transition-colors duration-micro placeholder:text-ink-2 disabled:cursor-not-allowed disabled:bg-sunk disabled:text-ink-2 aria-[invalid=true]:border-danger active:border-ink-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus [@media(pointer:coarse)]:min-h-11 [@media(pointer:coarse)]:text-md"
          :class="[HEIGHT[sz], clearable && modelValue != null && !disabled ? 'pe-24' : 'pe-11']"
          :aria-invalid="error ? 'true' : undefined"
          :aria-describedby="describedBy"
          @update:model-value="onQuery"
          @focus="onFocus"
          @mouseup="onMouseUp"
        />
        <span v-if="clearable && modelValue != null && !disabled" class="absolute end-10 top-1/2 -translate-y-1/2 [@media(pointer:coarse)]:end-11">
          <UiButton variant="quiet" size="sm" icon="lucide-x" class="text-ink-2" :aria-label="__('Clear')" @click="clear" />
        </span>
        <ComboboxTrigger
          v-if="!disabled"
          class="absolute end-0 top-0 flex h-full w-10 items-center [@media(pointer:coarse)]:w-11 justify-center rounded-e-control text-ink-2 transition-colors duration-micro hover:text-ink"
          :aria-label="__('Show options')"
          tabindex="-1"
        >
          <span class="lucide-chevron-down size-4" aria-hidden="true"></span>
        </ComboboxTrigger>
      </ComboboxAnchor>
      <ComboboxPortal>
        <ComboboxContent
          ref="content"
          position="popper"
          :side-offset="4"
          :avoid-collisions="true"
          :collision-padding="8"
          fallback-axis-side-direction="start"
          class="z-[calc(var(--z-modal)+1)] w-[var(--reka-combobox-trigger-width)] min-w-48 max-w-[calc(100vw-1rem)] overflow-hidden rounded-control border border-line bg-paper-2 py-1 text-ink shadow-2 motion-safe:animate-[ui-enter_var(--dur-short)_var(--ease-out)]"
        >
          <ComboboxViewport class="max-h-[min(20rem,calc(var(--reka-combobox-content-available-height)_-_0.625rem))] overflow-auto">
            <ComboboxEmpty class="px-3 py-3 text-sm text-ink-2">
              <slot name="empty">{{ emptyText ?? __('No match') }}</slot>
            </ComboboxEmpty>
            <ComboboxGroup v-for="g in groups" :key="g.name">
              <ComboboxLabel v-if="g.name" class="px-3 pb-1 pt-2 text-xs font-medium text-ink-2">{{ g.name }}</ComboboxLabel>
              <ComboboxItem
                v-for="o in g.items"
                :key="String(o.value)"
                :value="o.value"
                :disabled="o.disabled"
                class="relative mx-1 flex cursor-default select-none items-center gap-2 rounded-control px-2 py-1 text-sm text-ink outline-none data-[disabled]:cursor-not-allowed data-[highlighted]:bg-accent-soft data-[state=checked]:font-semibold data-[disabled]:text-ink-2 [@media(pointer:coarse)]:min-h-11"
                :class="ITEM[sz]"
              >
                <slot name="option" :option="o" :selected="o.value === modelValue">
                  <!-- The label is never cut: on a narrow list (a phone) it wraps, and the hint drops below it. -->
                  <span class="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-2" data-testid="combo-option">
                    <span class="min-w-0 max-w-full break-words [overflow-wrap:anywhere]" data-testid="combo-option-label">{{ o.label }}</span>
                    <span v-if="o.hint" class="ms-auto min-w-0 max-w-full truncate text-xs font-normal tabular-nums text-ink-2">{{ o.hint }}</span>
                  </span>
                </slot>
                <ComboboxItemIndicator class="shrink-0 text-accent-text"
                  ><span class="lucide-check size-4" aria-hidden="true"></span
                ></ComboboxItemIndicator>
              </ComboboxItem>
            </ComboboxGroup>
            <!-- Shown here, read with the field (the hidden copy below): a listbox owns only options and groups. -->
            <p v-if="more > 0" class="px-3 py-2 text-xs text-ink-2" aria-hidden="true">{{ __('Keep typing to narrow the list') }}</p>
          </ComboboxViewport>
        </ComboboxContent>
      </ComboboxPortal>
    </ComboboxRoot>
    <span v-if="open && more > 0" :id="inputId + '-more'" class="sr-only">{{ __('Keep typing to narrow the list') }}</span>
    <p v-if="error" :id="inputId + '-err'" data-part="error" :data-testid="testid ? testid + '-error' : undefined" class="flex items-start gap-1.5 text-sm font-medium text-danger">
      <span class="lucide-circle-alert mt-0.5 size-4 shrink-0" aria-hidden="true"></span><span><span class="sr-only">{{ __('Error:') }} </span>{{ error }}</span>
    </p>
    <p v-else-if="help" :id="inputId + '-help'" data-part="help" class="text-sm text-ink-2">{{ help }}</p>
  </div>
</template>
