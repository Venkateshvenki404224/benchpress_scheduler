<script setup lang="ts">
// Webhook list for admins (ux spec 44 section 6.9): add, edit, Send test (the receiver's status code shows on the
// row), Rotate secret and Delete. Rotate and Delete ask first through UiAlertDialog (section 9, rows 10 and 11). No
// success toast: the row appears, changes or leaves the list, and a new or rotated secret opens SecretDialog once.
// Secrets are never listed.
import { computed, onMounted, ref } from 'vue'
import { __, plural } from '@/i18n'
import { UiAlertDialog, UiBadge, UiButton, UiDataState, UiEmptyState, UiSkeleton, UiVisuallyHidden, stateOf } from '@/components/ui'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import WebhookDialog, { type Webhook } from './WebhookDialog.vue'
import SecretDialog from './SecretDialog.vue'
import { WEBHOOK_EVENTS } from './state'

const emit = defineEmits<{ count: [number]; paused: [number] }>()

const hooks = ref<Webhook[] | null>(null)
const loading = ref(true)
const error = ref<unknown>(null)
const editing = ref<Webhook | null>(null)
const dialogOpen = ref(false)
const secret = ref('')
const secretOpen = ref(false)
const deleting = ref<Webhook | null>(null)
const deleteOpen = ref(false)
const deleteError = ref('')
const rotating = ref<Webhook | null>(null)
const rotateOpen = ref(false)
const rotateError = ref('')
const busy = ref<string | null>(null)
const state = computed(() => stateOf({ loading: loading.value, data: hooks.value, error: error.value }))

// Identical rows (same address, events, state and reason) collapse into one with a count; actions act on the first.
const rows = computed(() => {
  const m = new Map<string, Webhook & { dupes: number }>()
  for (const h of hooks.value || []) {
    const k = [h.url, [...h.events].sort().join(','), h.is_active, h.paused_reason || ''].join('|')
    const hit = m.get(k)
    if (hit) hit.dupes++
    else m.set(k, { ...h, dupes: 1 })
  }
  return [...m.values()]
})
const results = ref<Record<string, { ok: boolean; text: string }>>({})
const EVENT_LABEL: Record<string, string> = Object.fromEntries(WEBHOOK_EVENTS.map((e) => [e.value, e.label]))
const eventsOf = (h: Webhook) => h.events.map((e) => (EVENT_LABEL[e] ? __(EVENT_LABEL[e]) : e)).join(', ')

async function load() {
  loading.value = true
  error.value = null
  try {
    hooks.value = (await api.get<Webhook[]>('integrations.list_webhooks')) || []
    emit('count', hooks.value.filter((h) => h.is_active).length)
    emit('paused', hooks.value.filter((h) => !h.is_active).length)
  } catch (e) {
    error.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)

function add() {
  editing.value = null
  dialogOpen.value = true
}
function edit(h: Webhook) {
  editing.value = h
  dialogOpen.value = true
}
function onSaved(r: { webhook: Webhook; secret?: string }) {
  if (r.secret) showSecret(r.secret)
  load()
}
function showSecret(s: string) {
  secret.value = s
  secretOpen.value = true
}
function secretToggle(v: boolean) {
  secretOpen.value = v
  if (!v) secret.value = ''
}

function askRotate(h: Webhook) {
  rotating.value = h
  rotateError.value = ''
  rotateOpen.value = true
}
async function confirmRotate() {
  const h = rotating.value
  if (!h) return
  busy.value = h.name
  rotateError.value = ''
  try {
    const r = await api.post<{ secret: string }>('integrations.rotate_webhook_secret', { name: h.name })
    rotateOpen.value = false
    showSecret(r.secret)
  } catch (e) {
    rotateError.value = errorMessage(e)
  } finally {
    busy.value = null
  }
}
async function sendTest(h: Webhook) {
  busy.value = h.name
  try {
    const r = await api.post<{ status_code: number; excerpt: string }>('integrations.send_test_webhook', { name: h.name })
    const ok = r.status_code >= 200 && r.status_code < 300
    results.value = { ...results.value, [h.name]: { ok, text: __('Test sent. The receiver answered with status {0}.', [r.status_code]) + (r.excerpt && !ok ? ' ' + r.excerpt : '') } }
  } catch (e) {
    results.value = { ...results.value, [h.name]: { ok: false, text: __('Test not delivered: {0}', [errorMessage(e)]) } }
  } finally {
    busy.value = null
  }
}
function askDelete(h: Webhook) {
  deleting.value = h
  deleteError.value = ''
  deleteOpen.value = true
}
async function confirmDelete() {
  const h = deleting.value
  if (!h) return
  busy.value = h.name
  deleteError.value = ''
  try {
    await api.post('integrations.delete_webhook', { name: h.name })
    deleteOpen.value = false
    load()
  } catch (e) {
    deleteError.value = errorMessage(e)
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <div class="grid gap-3" data-testid="webhooks">
    <UiDataState :state="state" :label="__('Webhooks')" :heading-level="3" :home-to="null" @retry="load">
      <template #loading>
        <UiVisuallyHidden>{{ __('Loading {0}', [__('Webhooks')]) }}</UiVisuallyHidden>
        <UiSkeleton :rows="2" height="h-16" :delay="1000" :announce="false" />
      </template>
      <template #error>
        <div role="alert" class="grid justify-items-start gap-2" data-testid="webhooks-error">
          <p class="text-sm font-semibold text-ink">{{ __('{0} did not load', [__('Webhooks')]) }}</p>
          <p class="text-sm text-ink-2">{{ __('The server ran into a problem. Trying again may help.') }}</p>
          <UiButton size="sm" :label="__('Try again')" @click="load" />
        </div>
      </template>
      <template #empty>
        <UiEmptyState :panel="false" icon="lucide-webhook" :title="__('No webhooks yet')" data-testid="webhooks-empty">
          {{ __('Add an address to receive booking events.') }}
          <div class="mt-4"><UiButton variant="primary" icon="lucide-plus" :label="__('Add webhook')" data-testid="webhook-add" @click="add" /></div>
        </UiEmptyState>
      </template>

      <ul class="divide-y divide-line border-y border-line">
        <li v-for="h in rows" :key="h.name" class="grid gap-2 py-3" :data-testid="'webhook-' + h.name">
          <div class="flex flex-wrap items-start gap-2">
            <span class="min-w-0 flex-1 break-all font-mono text-sm text-ink" data-testid="webhook-row-url">{{ h.url }}</span>
            <UiBadge v-if="h.dupes > 1" :label="__('{0} copies', [h.dupes])" data-testid="webhook-dupes" />
            <UiBadge :tone="h.is_active ? 'success' : 'neutral'" :label="h.is_active ? __('On') : __('Paused')" />
          </div>
          <p class="text-sm text-ink-2">{{ eventsOf(h) }}</p>
          <p v-if="h.paused_reason" class="break-words text-sm text-warn" data-testid="webhook-paused">{{ __('Paused: {0}', [h.paused_reason]) }}</p>
          <p v-if="h.failure_count" class="text-sm tabular-nums text-ink-2">{{ plural(h.failure_count, '{0} failed delivery in a row', '{0} failed deliveries in a row') }}</p>
          <p
            v-if="results[h.name]"
            role="status"
            class="inline-flex items-start gap-1.5 text-sm"
            :class="results[h.name].ok ? 'text-ink' : 'text-danger'"
            data-testid="webhook-test-result"
          >
            <span class="mt-0.5 size-4 shrink-0" :class="results[h.name].ok ? 'lucide-circle-check text-ok' : 'lucide-circle-alert'" aria-hidden="true"></span
            >{{ results[h.name].text }}
          </p>
          <div class="flex flex-wrap gap-2">
            <UiButton size="sm" :label="__('Send test')" :loading="busy === h.name && !deleteOpen && !rotateOpen" data-testid="webhook-test" @click="sendTest(h)" />
            <UiButton size="sm" :label="__('Edit')" data-testid="webhook-edit" @click="edit(h)" />
            <UiButton size="sm" :label="__('Rotate secret')" data-testid="webhook-rotate" @click="askRotate(h)" />
            <UiButton size="sm" variant="danger" :label="__('Delete')" data-testid="webhook-delete" @click="askDelete(h)" />
          </div>
        </li>
      </ul>
      <div class="mt-3"><UiButton variant="primary" icon="lucide-plus" :label="__('Add webhook')" data-testid="webhook-add" @click="add" /></div>
    </UiDataState>

    <WebhookDialog v-model:open="dialogOpen" :hook="editing" @saved="onSaved" />
    <SecretDialog :open="secretOpen" :secret="secret" @update:open="secretToggle" />
    <UiAlertDialog
      v-model:open="deleteOpen"
      :title="__('Delete this webhook?')"
      :description="__('Booking events stop going to this address. Past deliveries stay in the Activity log.')"
      :confirm-label="__('Delete webhook')"
      :cancel-label="__('Keep webhook')"
      :loading="!!busy && deleteOpen"
      confirm-testid="webhook-delete-confirm"
      cancel-testid="webhook-delete-keep"
      data-testid="webhook-delete-dialog"
      @confirm="confirmDelete"
    >
      <p v-if="deleting" class="break-all font-mono text-sm text-ink">{{ deleting.url }}</p>
      <p v-if="deleteError" role="alert" class="mt-2 text-sm font-medium text-danger" data-testid="webhook-delete-error">{{ deleteError }}</p>
    </UiAlertDialog>
    <UiAlertDialog
      v-model:open="rotateOpen"
      :title="__('Rotate the signing secret?')"
      :description="__('The old secret stops working at once. Update your receiver with the new secret, which is shown only once.')"
      :confirm-label="__('Rotate secret')"
      :cancel-label="__('Keep current secret')"
      :loading="!!busy && rotateOpen"
      confirm-testid="webhook-rotate-confirm"
      cancel-testid="webhook-rotate-keep"
      data-testid="webhook-rotate-dialog"
      @confirm="confirmRotate"
    >
      <p v-if="rotateError" role="alert" class="text-sm font-medium text-danger" data-testid="webhook-rotate-error">{{ rotateError }}</p>
    </UiAlertDialog>
  </div>
</template>
