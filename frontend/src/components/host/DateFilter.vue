<script setup lang="ts">
// One date filter on Bookings (ux spec 44 section 6.4): its label, a UiButton that opens a UiPopover with a
// UiCalendar, and "Clear date" while a date is set. The value is 'YYYY-MM-DD' or ''. The button shows the date in the
// viewer's locale ("Any date" when empty) and is named by the label plus that text. Picking a day closes the popover
// and focus returns to the button. Test id: date-<label> on the button (kept).
import { computed, ref, useId } from 'vue'
import { UiButton, UiCalendar, UiPopover } from '@/components/ui'
import { __, pageLocale } from '@/i18n'

const props = defineProps<{ modelValue: string; label: string }>()
const emit = defineEmits<{ 'update:modelValue': [string] }>()
const open = ref(false)
const id = useId()

// A calendar day, not an instant: format it at noon UTC in UTC so no zone moves it to another day.
const shown = computed(() => {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(props.modelValue || '')) return __('Any date')
  const d = new Date(props.modelValue + 'T12:00:00Z')
  return isNaN(d.getTime()) ? props.modelValue : new Intl.DateTimeFormat(pageLocale(), { timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric' }).format(d)
})
function pick(v: string | null) {
  emit('update:modelValue', v || '')
  open.value = false
}
</script>

<template>
  <div class="min-w-0">
    <span :id="id + '-label'" class="mb-1 block text-sm font-medium text-ink">{{ label }}</span>
    <div class="flex items-center gap-1">
      <UiPopover v-model:open="open" :title="label">
        <template #trigger>
          <UiButton
            class="w-40 justify-start"
            icon="lucide-calendar"
            :aria-labelledby="id + '-label ' + id + '-value'"
            :data-testid="'date-' + label"
          >
            <span :id="id + '-value'" class="truncate tabular-nums" :class="modelValue ? 'text-ink' : 'text-ink-2'">{{ shown }}</span>
          </UiButton>
        </template>
        <!-- initial-focus (Reka CalendarRoot): opening puts focus on the selected day, else today, as the APG date
             picker does, not on "Previous month" (T-38 apg-datepicker). -->
        <UiCalendar :model-value="modelValue || null" :aria-label="label" initial-focus @update:model-value="pick" />
      </UiPopover>
      <UiButton
        v-if="modelValue"
        variant="quiet"
        icon="lucide-x"
        :aria-label="__('Clear the {0} date', [label])"
        @click="emit('update:modelValue', '')"
      />
    </div>
  </div>
</template>
