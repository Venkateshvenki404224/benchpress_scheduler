<script setup lang="ts">
// UiSkeleton: grey placeholder rows in the final layout while data loads. It appears only after `delay` ms, so a fast
// load does not flash. On its own it marks itself busy and says "Loading" to screen readers; inside UiDataState,
// which carries aria-busy and the "Loading {0}" line for the whole region, it is pure decoration (announce false).
// Reka: https://reka-ui.com/docs/utilities/primitive
//   parts: Primitive (as div)
// APG: none (a placeholder; aria-busy with hidden "Loading", or aria-hidden inside UiDataState)
//   WAI: https://www.w3.org/WAI/ARIA/apg/practices/hiding-semantics/
// Keyboard: None.
//
//   <UiSkeleton :rows="3" />                      three 48 px rows after 300 ms
//   <UiSkeleton :rows="1" height="h-72" :delay="0" />
//
// Props kept: rows (3), height (a height class per row, 'h-12' = 48 px; the old 'h-bc-row' still works), delay (ms,
// 300). New: announce (true: aria-busy and a hidden "Loading"; false: aria-hidden), label (the hidden words).
// No shimmer: a still sunk fill (calm, and nothing to stop under reduced motion). Attributes land on the root.
import { onMounted, onUnmounted, ref } from 'vue'
import { Primitive } from 'reka-ui'

defineOptions({ name: 'UiSkeleton' })

const props = withDefaults(defineProps<{ rows?: number; height?: string; delay?: number; announce?: boolean; label?: string }>(), {
  rows: 3,
  height: 'h-12',
  delay: 300,
  announce: true,
  label: undefined,
})
const show = ref(props.delay <= 0)
let t: number | undefined
onMounted(() => {
  if (!show.value) t = window.setTimeout(() => (show.value = true), props.delay)
})
onUnmounted(() => t && window.clearTimeout(t))
</script>

<template>
  <Primitive
    as="div"
    class="flex flex-col gap-2"
    data-part="skeleton"
    :aria-busy="announce ? 'true' : undefined"
    :aria-hidden="announce ? undefined : 'true'"
  >
    <span v-if="announce" class="sr-only">{{ label ?? __('Loading') }}</span>
    <template v-if="show">
      <div v-for="i in rows" :key="i" class="rounded-control bg-sunk" :class="height" aria-hidden="true"></div>
    </template>
  </Primitive>
</template>
