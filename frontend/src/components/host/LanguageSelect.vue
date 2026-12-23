<script setup lang="ts">
// The language of the signed-in person's pages (User > Language), used by Settings and AccountForm: Frappe's enabled
// languages in their own names. A saved language that is no longer enabled still shows. Empty means the site's
// language. `unread`: the person's own language did not load, so the field is off and says so.
import { computed, onMounted, ref } from 'vue'
import { createResource } from 'frappe-ui'
import { UiSelect } from '@/components/ui'
import { __ } from '@/i18n'

interface Language {
  language_code: string
  language_name: string
}

const props = defineProps<{ modelValue: string; error?: string; disabled?: boolean; unread?: boolean }>()
const emit = defineEmits<{ 'update:modelValue': [string] }>()

const languages = createResource<Language[]>({ url: 'frappe.translate.get_all_languages', method: 'GET' })
const rows = ref<Language[]>([])
const failed = ref(false)

onMounted(async () => {
  try {
    const data = await languages.fetch({ with_language_name: true })
    if (Array.isArray(data)) rows.value = data
    else failed.value = true
  } catch {
    failed.value = true
  }
})

/** The name of a code that is not in the list: the browser's own name for it, else the code. */
function nameOf(code: string): string {
  try {
    return new Intl.DisplayNames([code], { type: 'language' }).of(code) || code
  } catch {
    return code
  }
}

const help = computed(() => {
  if (props.unread) return __('Your language did not load. Reload the page to try again.')
  return failed.value ? __('The languages did not load. Reload the page to try again.') : undefined
})
const options = computed(() => {
  const list = rows.value.map((row) => ({ value: row.language_code, label: row.language_name })).sort((a, b) => a.label.localeCompare(b.label))
  if (props.modelValue && !list.some((option) => option.value === props.modelValue)) list.unshift({ value: props.modelValue, label: nameOf(props.modelValue) })
  return list
})
</script>

<template>
  <UiSelect
    :model-value="modelValue || null"
    :options="options"
    :label="__('Language')"
    :placeholder="unread ? '' : __('Site language')"
    :help="help"
    :error="error"
    :disabled="disabled || unread || failed"
    data-testid="f-language"
    @update:model-value="(v) => emit('update:modelValue', String(v))"
  />
</template>
