<script setup lang="ts">
// Questions tab (44-ux-spec.md section 6.2): "Always asked" (Name and Email, locked rows), then "Your questions":
// question, answer type, required, choices for dropdown / radio / checkboxes, move up, move down, remove. Moving uses
// buttons (keyboard friendly) rather than drag. A new question's key follows its label until the type is saved.
// Removing a question does not ask: nothing changes until Save, and leaving with changes asks (ux spec section 9).
import { __ } from '@/i18n'
import { nextTick, toRaw } from 'vue'
import { UiButton, UiInput, UiSelect, UiSwitch } from '@/components/ui'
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
const FIXED = [
  { k: 'name', l: __('Name') },
  { k: 'email', l: __('Email') },
]

// A stable key per row, so typing a new question's label (which renames its key) does not re-mount the row.
const rowIds = new WeakMap<QuestionRow, number>()
let nextId = 0
function rowKey(q: QuestionRow): number {
  const raw = toRaw(q)
  if (!rowIds.has(raw)) rowIds.set(raw, ++nextId)
  return rowIds.get(raw)!
}

async function add() {
  const taken = props.form.questions.map((q) => q.key)
  props.form.questions.push({ key: questionKey('', taken), label: '', type: 'short text', required: false, options: '', isNew: true })
  // focus the new question once it renders
  await nextTick()
  document.querySelector<HTMLInputElement>(`[data-testid="q-label-${props.form.questions.length - 1}"]`)?.focus()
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
  <div class="flex flex-col gap-6" data-testid="tab-questions">
    <section class="flex flex-col gap-2" aria-labelledby="et-q-fixed">
      <h3 id="et-q-fixed" class="text-md font-semibold text-ink">{{ __('Always asked') }}</h3>
      <ul class="flex flex-col divide-y divide-line rounded-control border border-line">
        <li v-for="f in FIXED" :key="f.k" class="flex min-h-11 items-center gap-3 px-3" :data-testid="'fixed-' + f.k">
          <span class="lucide-lock size-4 shrink-0 text-ink-2" aria-hidden="true"></span>
          <span class="flex-1 text-sm font-medium text-ink">{{ f.l }}</span>
          <span class="text-sm text-ink-2">{{ __('Required') }}</span>
        </li>
      </ul>
    </section>

    <section class="flex flex-col gap-3" aria-labelledby="et-q-own">
      <h3 id="et-q-own" class="text-md font-semibold text-ink">{{ __('Your questions') }}</h3>
      <p v-if="!form.questions.length" class="text-sm text-ink-2" data-testid="questions-empty">{{ __('No extra questions. Name and email are always asked.') }}</p>

      <ol v-if="form.questions.length" class="flex flex-col divide-y divide-line border-y border-line" :aria-label="__('Your questions')">
        <li v-for="(q, i) in form.questions" :key="rowKey(q)" class="flex flex-col gap-3 py-4" :data-testid="'question-' + i">
          <div class="grid gap-3 sm:grid-cols-[1fr_12rem]">
            <UiInput
              :model-value="q.label"
              :label="__('Question {0}', [i + 1])"
              :name="'questions.' + i + '.label'"
              maxlength="140"
              :error="errors['questions.' + i + '.label']"
              :data-testid="'q-label-' + i"
              autocomplete="off"
              @update:model-value="(v: string) => setLabel(q, i, v)"
            />
            <UiSelect :model-value="q.type" :options="typeOptions" :label="__('Answer type')" :data-testid="'q-type-' + i" @update:model-value="(v) => onType(q, v)" />
          </div>

          <fieldset v-if="isChoice(q)" class="flex flex-col gap-2" :data-testid="'q-options-' + i">
            <legend class="mb-1 text-sm font-medium text-ink">{{ __('Choices') }}</legend>
            <div v-for="(o, k) in optionList(q)" :key="k" class="flex items-start gap-2">
              <UiInput
                :model-value="o"
                :label="__('Choice {0}', [k + 1])"
                hide-label
                maxlength="140"
                class="flex-1"
                :error="k === 0 ? errors['questions.' + i + '.options'] : undefined"
                :data-testid="`q-option-${i}-${k}`"
                autocomplete="off"
                @update:model-value="(v: string) => setOption(q, k, v)"
              />
              <UiButton variant="quiet" icon="lucide-x" :aria-label="__('Remove choice {0}', [k + 1])" :disabled="optionList(q).length <= 1" @click="removeOption(q, k)" />
            </div>
            <div><UiButton variant="quiet" size="sm" icon="lucide-plus" :label="__('Add choice')" :data-testid="'q-add-option-' + i" @click="addOption(q)" /></div>
          </fieldset>

          <div class="flex flex-wrap items-center justify-between gap-2">
            <UiSwitch v-model="q.required" :label="__('Required')" :data-testid="'q-required-' + i" />
            <div class="flex items-center gap-1">
              <UiButton variant="quiet" icon="lucide-arrow-up" :aria-label="__('Move question {0} up', [i + 1])" :disabled="i === 0" :data-testid="'q-up-' + i" @click="move(i, -1)" />
              <UiButton
                variant="quiet"
                icon="lucide-arrow-down"
                :aria-label="__('Move question {0} down', [i + 1])"
                :disabled="i === form.questions.length - 1"
                :data-testid="'q-down-' + i"
                @click="move(i, 1)"
              />
              <UiButton variant="quiet" icon="lucide-trash-2" :aria-label="__('Remove question {0}', [i + 1])" :data-testid="'q-remove-' + i" @click="remove(i)" />
            </div>
          </div>
        </li>
      </ol>

      <div><UiButton variant="secondary" icon="lucide-plus" :label="__('Add question')" data-testid="add-question" @click="add" /></div>
    </section>
  </div>
</template>
