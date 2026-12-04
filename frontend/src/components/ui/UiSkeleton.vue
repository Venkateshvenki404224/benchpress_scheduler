<script setup lang="ts">
// Skeleton rows (`skeleton`, 48 px rows by default). Appears only after `delay` ms (300 by default) so fast loads
// do not flash (design/shell.md §5). aria-busy on the wrapper.
import { onMounted, onUnmounted, ref } from 'vue'

const props = withDefaults(defineProps<{ rows?: number; height?: string; delay?: number }>(), {
  rows: 3,
  height: 'h-bc-row',
  delay: 300,
})
const show = ref(props.delay <= 0)
let t: number | undefined
onMounted(() => {
  if (!show.value) t = window.setTimeout(() => (show.value = true), props.delay)
})
onUnmounted(() => t && window.clearTimeout(t))
</script>

<template>
  <div aria-busy="true" :aria-label="__('Loading')">
    <template v-if="show">
      <div v-for="i in rows" :key="i" class="skeleton mb-2 rounded-md" :class="height"></div>
    </template>
  </div>
</template>
