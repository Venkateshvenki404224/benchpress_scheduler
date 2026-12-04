<script setup lang="ts">
// Questions tab (QuestionEditor): "Name" and "Email" are always asked (locked rows), then the host's own questions:
// label, type, required, options for dropdown / radio / checkboxes, move up / down, remove. Reordering uses buttons
// (keyboard friendly) rather than drag only. A new question's key follows its label until the type is saved.
import { __ } from '@/i18n'
import { UiInput, UiSelect, UiSwitch, UiTooltip } from '@/components/ui'
import { CHOICE_TYPES, QUESTION_TYPES, cleanOptions, questionKey, type EventTypeForm, type FieldErrors, type QuestionRow, type QuestionType } from './model'

const props = defineProps<{ form: EventTypeForm; errors: FieldErrors }>()

const TYPE_LABEL: Record<QuestionType, string> = {
  'short text': __('Short text'),
  'long text': __('Long text'),
  email: __('Email'),
  phone: __('Phone'),
  dropdown: __('Dropdown'),
  radio: __('Radio buttons'),
  checkboxes: __('Checkboxes'),
  checkbox: __('Single checkbox'),
}
const typeOptions = QUESTION_TYPES.map((t) => ({ value: t, label: TYPE_LABEL[t] }))

function add() {
  const taken = props.form.questions.map((q) => q.key)
  props.form.questions.push({ key: questionKey('', taken), label: '', type: 'short text', required: false, options: '', isNew: true })
  // focus the new label once it renders
  requestAnimationFrame(() => document.querySelector<HTMLInputElement>(`[data-testid="q-label-${props.form.questions.length - 1}"]`)?.focus())
}
function remove(i: number) {
  props.form.questions.splice(i, 1)
}
function move(i: number, by: -1 | 1) {
  const j = i + by
  if (j < 0 || j >= props.form.questions.length) return
  const [q] = props.form.questions.splice(i, 1)
  props.form.questions.splice(j, 0, q)
}
function setLabel(q: QuestionRow, i: number, v: string) {
  q.label = v
  if (q.isNew) q.key = questionKey(v, props.form.questions.filter((_, k) => k !== i).map((x) => x.key))
}
const optionList = (q: QuestionRow) => {
  const o = q.options.split('\n')
  return o.length ? o : ['']
}
function setOption(q: QuestionRow, k: number, v: string) {
  const o = optionList(q)
  o[k] = v
  q.options = o.join('\n')
}
function addOption(q: QuestionRow) {
  q.options = [...optionList(q), ''].join('\n')
}
function removeOption(q: QuestionRow, k: number) {
  const o = optionList(q)
  o.splice(k, 1)
  q.options = o.join('\n')
}
const isChoice = (q: QuestionRow) => CHOICE_TYPES.includes(q.type)
function onType(q: QuestionRow, v: string | number | null) {
  q.type = v as QuestionType
  if (isChoice(q) && !cleanOptions(q.options).length) q.options = ''
}
</script>

<template>
  <div class="grid gap-3" data-testid="tab-questions">
    <div v-for="f in [{ k: 'name', l: __('Name') }, { k: 'email', l: __('Email') }]" :key="f.k" class="flex items-center gap-3 rounded-md border border-line bg-subtle px-3 py-2" :data-testid="'fixed-' + f.k">
      <UiTooltip :text="__('Always asked')">
        <span class="inline-flex size-6 items-center justify-center text-ink-muted" tabindex="0" :aria-label="__('Always asked')"><span class="lucide-lock size-4" aria-hidden="true"></span></span>
      </UiTooltip>
      <span class="flex-1 text-sm font-semibold text-ink">{{ f.l }}</span>
      <span class="text-xs text-ink-faint">{{ __('Required') }}</span>
    </div>

    <p v-if="!form.questions.length" class="text-sm text-ink-muted" data-testid="questions-empty">{{ __('No extra questions. Name and email are always asked.') }}</p>

    <ol class="grid gap-3" :aria-label="__('Your questions')">
      <li v-for="(q, i) in form.questions" :key="q.key + ':' + i" class="rounded-md border border-line bg-surface p-3" :data-testid="'question-' + i">
        <div class="grid gap-3 sm:grid-cols-[1fr_12rem]">
          <UiInput
            :model-value="q.label"
            :label="__('Question')"
            maxlength="140"
            :error="errors['questions.' + i + '.label']"
            :data-testid="'q-label-' + i"
            autocomplete="off"
            @update:model-value="(v: string) => setLabel(q, i, v)"
          />
          <UiSelect :model-value="q.type" :options="typeOptions" :label="__('Answer type')" :data-testid="'q-type-' + i" @update:model-value="(v) => onType(q, v)" />
        </div>

        <fieldset v-if="isChoice(q)" class="mt-3 grid gap-2" :data-testid="'q-options-' + i">
          <legend class="form-label">{{ __('Choices') }}</legend>
          <div v-for="(o, k) in optionList(q)" :key="k" class="flex items-start gap-2">
            <UiInput :model-value="o" :label="__('Choice {0}', [k + 1])" hide-label maxlength="140" class="flex-1" :data-testid="`q-option-${i}-${k}`" autocomplete="off" @update:model-value="(v: string) => setOption(q, k, v)" />
            <button type="button" class="btn btn-ghost btn-icon min-h-11 !w-11" :aria-label="__('Remove choice {0}', [k + 1])" :disabled="optionList(q).length <= 1" @click="removeOption(q, k)">
              <span class="lucide-x size-4" aria-hidden="true"></span>
            </button>
          </div>
          <p v-if="errors['questions.' + i + '.options']" class="form-error">{{ errors['questions.' + i + '.options'] }}</p>
          <div><button type="button" class="btn btn-ghost btn-sm max-lg:min-h-11" :data-testid="'q-add-option-' + i" @click="addOption(q)"><span class="lucide-plus size-4" aria-hidden="true"></span>{{ __('Add choice') }}</button></div>
        </fieldset>

        <div class="mt-2 flex flex-wrap items-center justify-between gap-2">
          <UiSwitch v-model="q.required" :label="__('Required')" :data-testid="'q-required-' + i" />
          <div class="flex items-center gap-1">
            <button type="button" class="btn btn-ghost btn-icon min-h-11 !w-11" :aria-label="__('Move question {0} up', [i + 1])" :disabled="i === 0" :data-testid="'q-up-' + i" @click="move(i, -1)">
              <span class="lucide-arrow-up size-4" aria-hidden="true"></span>
            </button>
            <button type="button" class="btn btn-ghost btn-icon min-h-11 !w-11" :aria-label="__('Move question {0} down', [i + 1])" :disabled="i === form.questions.length - 1" :data-testid="'q-down-' + i" @click="move(i, 1)">
              <span class="lucide-arrow-down size-4" aria-hidden="true"></span>
            </button>
            <button type="button" class="btn btn-ghost btn-icon min-h-11 !w-11 text-danger" :aria-label="__('Remove question {0}', [i + 1])" :data-testid="'q-remove-' + i" @click="remove(i)">
              <span class="lucide-trash-2 size-4" aria-hidden="true"></span>
            </button>
          </div>
        </div>
      </li>
    </ol>

    <div><button type="button" class="btn btn-outline max-lg:min-h-11" data-testid="add-question" @click="add"><span class="lucide-plus size-4" aria-hidden="true"></span>{{ __('Add question') }}</button></div>
  </div>
</template>
