<script setup lang="ts">
// Tabs on reka-ui's Tabs parts (design notes §6.5). Panels come from slots named `tab-<value>`; an optional
// `label-<value>` slot replaces a label. `keepAlive` keeps every panel mounted (hidden) so form state survives.
//   <UiTabs v-model="tab" :tabs="tabs" aria-label="Event type sections"><template #tab-basics>...</template></UiTabs>
import { computed } from 'vue'
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'
import UiTooltip from './UiTooltip.vue'

export interface UiTab {
  value: string
  label: string
  count?: number
  disabled?: boolean
  disabledReason?: string
  hidden?: boolean
  error?: boolean
}
const props = withDefaults(
  defineProps<{
    modelValue?: string
    tabs: UiTab[]
    ariaLabel: string
    variant?: 'line' | 'segmented'
    activation?: 'automatic' | 'manual'
    keepAlive?: boolean
  }>(),
  { variant: 'line', activation: 'automatic' },
)
defineEmits<{ 'update:modelValue': [string] }>()
const visible = computed(() => props.tabs.filter((t) => !t.hidden))
const seg = computed(() => props.variant === 'segmented')
</script>

<template>
  <TabsRoot
    :model-value="modelValue ?? visible[0]?.value"
    :activation-mode="activation"
    orientation="horizontal"
    @update:model-value="(v) => $emit('update:modelValue', String(v))"
  >
    <TabsList
      :aria-label="ariaLabel"
      :class="seg ? 'segmented' : 'tabs relative max-lg:snap-x max-lg:snap-proximity'"
    >
      <UiTooltip v-for="t in visible" :key="t.value" :text="t.disabledReason" :disabled="!t.disabled || !t.disabledReason" side="bottom">
        <span class="inline-flex shrink-0 snap-start">
          <TabsTrigger
            :value="t.value"
            :disabled="t.disabled"
            :class="[
              seg ? 'segmented-item min-h-11' : 'tab min-h-11',
              seg && modelValue === t.value ? 'segmented-item-active' : '',
              t.disabled ? 'cursor-not-allowed text-ink-disabled' : '',
            ]"
          >
            <slot :name="'label-' + t.value" :tab="t">{{ t.label }}</slot>
            <span v-if="t.count !== undefined" class="tab-count tabular-nums">{{ t.count }}</span>
            <template v-if="t.error"
              ><span class="ml-1 inline-block size-1.5 rounded-full bg-danger-solid" aria-hidden="true"></span
              ><span class="sr-only">{{ __('has errors') }}</span></template
            >
            <span v-if="t.disabled && t.disabledReason" class="sr-only">{{ t.disabledReason }}</span>
          </TabsTrigger>
        </span>
      </UiTooltip>
    </TabsList>
    <TabsContent
      v-for="t in visible"
      :key="t.value"
      :value="t.value"
      :force-mount="keepAlive ? true : undefined"
      class="focus-visible:outline-none data-[state=inactive]:hidden"
    >
      <slot :name="'tab-' + t.value" />
    </TabsContent>
  </TabsRoot>
</template>
