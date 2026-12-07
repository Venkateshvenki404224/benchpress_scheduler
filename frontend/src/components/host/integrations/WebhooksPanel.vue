<script setup lang="ts">
// Webhook list for admins: add, edit, delete, rotate secret, Send test (shows the status code). Secrets are never
// listed; a new or rotated secret appears once in SecretDialog.
import { computed, onMounted, ref } from 'vue'
import { __, plural } from '@/i18n'
import { UiDialog, UiEmptyState } from '@/components/ui'
import StateMessage from '@/components/common/StateMessage.vue'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import WebhookDialog, { type Webhook } from './WebhookDialog.vue'
import SecretDialog from './SecretDialog.vue'

const emit = defineEmits<{ count: [number] }>()

const hooks = ref<Webhook[]>([])
const loading = ref(true)
const error = ref<unknown>(null)
const editing = ref<Webhook | null>(null)
const dialogOpen = ref(false)
const secret = ref('')
const secretOpen = ref(false)
const deleting = ref<Webhook | null>(null)
const busy = ref<string | null>(null)
// Identical rows (same address, events, state and reason) collapse into one with a count; actions act on the first.
const rows = computed(() => {
  const m = new Map<string, Webhook & { dupes: number }>()
  for (const h of hooks.value) {
    const k = [h.url, [...h.events].sort().join(','), h.is_active, h.paused_reason || ''].join('|')
    const hit = m.get(k)
    if (hit) hit.dupes++
    else m.set(k, { ...h, dupes: 1 })
  }
  return [...m.values()]
})
const results = ref<Record<string, { ok: boolean; text: string }>>({})

async function load() {
  loading.value = true
  error.value = null
  try {
    hooks.value = (await api.get<Webhook[]>('integrations.list_webhooks')) || []
    emit('count', hooks.value.filter((h) => h.is_active).length)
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
  toast.success(editing.value ? __('Saved') : __('Webhook added'))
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

async function rotate(h: Webhook) {
  busy.value = h.name
  try {
    const r = await api.post<{ secret: string }>('integrations.rotate_webhook_secret', { name: h.name })
    showSecret(r.secret)
  } catch (e) {
    toast.error(errorMessage(e))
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
async function confirmDelete() {
  const h = deleting.value
  if (!h) return
  busy.value = h.name
  try {
    await api.post('integrations.delete_webhook', { name: h.name })
    toast.success(__('Webhook deleted'))
    deleting.value = null
    load()
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = null
  }
}
</script>

<template>
  <div class="grid gap-3" data-testid="webhooks">
    <StateMessage v-if="loading && !hooks.length" state="loading" :rows="2" />
    <StateMessage v-else-if="error" state="error" :error="error" data-testid="webhooks-error" @retry="load" />
    <UiEmptyState v-else-if="!hooks.length" :panel="false" icon="lucide-webhook" :title="__('No webhooks yet')" data-testid="webhooks-empty">{{ __('Add an address to receive booking events.') }}</UiEmptyState>
    <ul v-else class="divide-y divide-line rounded-md border border-line">
      <li v-for="h in rows" :key="h.name" class="grid gap-2 p-3" :data-testid="'webhook-' + h.name">
        <div class="flex flex-wrap items-center gap-2">
          <span class="min-w-0 flex-1 break-all font-mono text-xs text-ink" data-testid="webhook-row-url">{{ h.url }}</span>
          <span v-if="h.dupes > 1" class="badge" data-testid="webhook-dupes">&times;{{ h.dupes }}</span>
          <span class="badge" :class="h.is_active ? 'bg-bc-success-bg text-bc-success-ink' : ''">{{ h.is_active ? __('On') : __('Paused') }}</span>
        </div>
        <p class="text-xs text-ink-muted">{{ h.events.join(', ') }}</p>
        <p v-if="h.paused_reason" class="truncate text-xs text-bc-warning-ink" :title="h.paused_reason" data-testid="webhook-paused">{{ __('Paused: {0}', [h.paused_reason]) }}</p>
        <p v-if="h.failure_count" class="text-xs text-ink-muted">{{ plural(h.failure_count, '{0} failed delivery in a row', '{0} failed deliveries in a row') }}</p>
        <p v-if="results[h.name]" role="status" class="text-xs font-semibold" :class="results[h.name].ok ? 'text-bc-success-ink' : 'text-bc-danger-ink'" data-testid="webhook-test-result">{{ results[h.name].text }}</p>
        <div class="flex flex-wrap gap-2">
          <button type="button" class="btn btn-outline btn-sm max-lg:min-h-11" :disabled="busy === h.name" data-testid="webhook-test" @click="sendTest(h)">{{ __('Send test') }}</button>
          <button type="button" class="btn btn-outline btn-sm max-lg:min-h-11" data-testid="webhook-edit" @click="edit(h)">{{ __('Edit') }}</button>
          <button type="button" class="btn btn-outline btn-sm max-lg:min-h-11" :disabled="busy === h.name" data-testid="webhook-rotate" @click="rotate(h)">{{ __('Rotate secret') }}</button>
          <button type="button" class="btn btn-outline-danger btn-sm max-lg:min-h-11" data-testid="webhook-delete" @click="deleting = h">{{ __('Delete') }}</button>
        </div>
      </li>
    </ul>
    <div>
      <button type="button" class="btn btn-primary max-lg:min-h-11" data-testid="webhook-add" @click="add"><span class="lucide-plus size-4" aria-hidden="true"></span>{{ __('Add webhook') }}</button>
    </div>

    <WebhookDialog v-model:open="dialogOpen" :hook="editing" @saved="onSaved" />
    <SecretDialog :open="secretOpen" :secret="secret" @update:open="secretToggle" />
    <UiDialog :open="!!deleting" :title="__('Delete this webhook?')" size="sm" tone="danger" icon="lucide-trash-2" role="alertdialog" data-testid="webhook-delete-dialog" @update:open="(v: boolean) => !v && (deleting = null)">
      <p class="text-sm text-ink-muted">{{ __('Events will stop being sent to this address. Past deliveries stay in the log.') }}</p>
      <p v-if="deleting" class="mt-2 break-all font-mono text-xs">{{ deleting.url }}</p>
      <template #actions>
        <button type="button" class="btn btn-outline max-lg:min-h-11" @click="deleting = null">{{ __('Keep it') }}</button>
        <button type="button" class="btn btn-danger max-lg:min-h-11" :disabled="!!busy" data-testid="webhook-delete-confirm" @click="confirmDelete">{{ __('Delete') }}</button>
      </template>
    </UiDialog>
  </div>
</template>
