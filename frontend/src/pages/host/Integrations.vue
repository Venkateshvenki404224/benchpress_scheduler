<script setup lang="ts">
// Integrations (plan 40 §4.1). Cards come from integrations.get_cards. The badge word comes only from `state`.
// A host sees only own connections and the mailbox line, with no key fields; an admin also sees the workspace
// cards (webhooks, Zoho CRM settings) and the link to the log. The Google and Zoho keys, the redirect addresses and
// the "not yet verified live" notes are for Benchpress staff only (System Manager): a Scheduler Admin gets a plain
// card with the status, one sentence and Connect / Disconnect once the keys are in. The server checks roles again.
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { __ } from '@/i18n'
import { UiDialog } from '@/components/ui'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { isAdmin, isSystemManager, session } from '@/stores/session'
import CalendarSelect from '@/components/host/integrations/CalendarSelect.vue'
import IntegrationCard from '@/components/host/integrations/IntegrationCard.vue'
import ClientForm from '@/components/host/integrations/ClientForm.vue'
import RedirectUris from '@/components/host/integrations/RedirectUris.vue'
import MailLine from '@/components/host/integrations/MailLine.vue'
import CrmSettings from '@/components/host/integrations/CrmSettings.vue'
import WebhooksPanel from '@/components/host/integrations/WebhooksPanel.vue'
import HealthPanel from '@/components/host/integrations/HealthPanel.vue'
import { PROVIDER_NAME, ZOHO_NOTE, plainBadge, plainLine, type Card, type CrmSettings as CrmSettingsData, type MailState } from '@/components/host/integrations/state'

interface CardsData {
  cards: Card[]
  mail: MailState
  crm_settings?: CrmSettingsData
}

const route = useRoute()
const router = useRouter()
const admin = computed(() => isAdmin())
const staff = computed(() => isSystemManager())
const keyed = (c: Card) => c.provider === 'google' || c.provider === 'zoho'
const data = ref<CardsData | null>(null)
const loading = ref(true)
const error = ref<unknown>(null)
const busy = ref<string | null>(null)
const disconnecting = ref<Card | null>(null)
const webhookCount = ref<number | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    data.value = await api.get<CardsData>('integrations.get_cards')
  } catch (e) {
    error.value = e
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  // Back from a provider sign-in: finish the Gmail link when asked, then clean the address.
  if (route.query.gmail) {
    try {
      const m = await api.post<MailState>('integrations.finish_gmail_connect', {})
      if (data.value) data.value.mail = m
    } catch (e) {
      toast.error(errorMessage(e))
    }
  }
  // The server sends oauth=failed (api/oauth.py). The text is fixed: a crafted link must not put its own words in a
  // trusted toast (SEC-12), so nothing from the address is shown.
  if (route.query.oauth === 'failed') toast.error(__('The sign-in did not finish.'))
  if (route.query.gmail || route.query.oauth) router.replace({ path: route.path })
  await load()
})

const scopeOf = (c: Card) => c.scope || (admin.value ? 'workspace' : 'host')
// Admin: workspace cards on top, own (host-scope) cards below. Host: own cards only, never the webhooks card.
const workspaceCards = computed(() => (admin.value ? (data.value?.cards || []).filter((c) => scopeOf(c) !== 'host') : []))
const ownCards = computed(() => (data.value?.cards || []).filter((c) => scopeOf(c) === 'host' && c.provider !== 'webhooks'))
const googleReady = computed(() => (data.value?.cards || []).some((c) => c.provider === 'google' && c.state !== 'not_configured'))
const showMail = computed(() => !!data.value?.mail && (!admin.value || !!session.host))

function webhookBadge(c: Card) {
  if (c.state === 'not_configured' || !webhookCount.value) return { label: __('None yet'), tone: 'neutral' }
  return { label: __('{0} active', [webhookCount.value]), tone: 'success' }
}
function webhookLine() {
  return webhookCount.value ? __('Signed requests are sent for every booking, reschedule and cancel.') : __('Add an address to receive booking events.')
}
function replace(card: Card) {
  if (!data.value) return
  data.value.cards = data.value.cards.map((c) => (c.provider === card.provider && scopeOf(c) === scopeOf(card) ? { ...card, scope: c.scope } : c))
}

async function connect(c: Card) {
  busy.value = c.provider
  try {
    const r = await api.post<{ url: string }>('integrations.begin_oauth', { provider: c.provider, scope: scopeOf(c) })
    if (r?.url) window.location.href = r.url
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = null
  }
}
async function test(c: Card) {
  busy.value = c.provider
  try {
    const card = await api.post<Card>('integrations.test_connection', { provider: c.provider, scope: scopeOf(c) })
    replace(card)
    if (card.state === 'connected') toast.success(__('Test passed'))
    else toast.error(__('Test failed: {0}', [card.reason || __('no reason given')]))
  } catch (e) {
    toast.error(__('Test failed: {0}', [errorMessage(e)]))
  } finally {
    busy.value = null
  }
}
async function confirmDisconnect() {
  const c = disconnecting.value
  if (!c) return
  busy.value = c.provider
  try {
    replace(await api.post<Card>('integrations.disconnect', { provider: c.provider, scope: scopeOf(c) }))
    toast.success(__('Disconnected'))
    disconnecting.value = null
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    busy.value = null
  }
}
const canLink = (c: Card) => ['not_connected', 'needs_reauth'].includes(c.state)
</script>

<template>
  <PageHeader :title="__('Integrations')" :subtitle="__('Calendars, meetings, email and webhooks')">
    <template #actions>
      <RouterLink v-if="admin" to="/integrations/log" class="btn btn-outline max-lg:min-h-11" data-testid="open-log"><span class="lucide-list-checks size-4" aria-hidden="true"></span>{{ __('Activity log') }}</RouterLink>
    </template>
  </PageHeader>

  <StateMessage v-if="loading && !data" state="loading" :rows="4" data-testid="integrations-loading" />
  <StateMessage v-else-if="error && !data" state="error" :error="error" data-testid="integrations-error" @retry="load" />

  <div v-else-if="data" class="grid gap-6" data-testid="integrations">
    <HealthPanel v-if="admin" />
    <h2 v-if="admin && ownCards.length" class="text-sm font-bold text-ink">{{ __('Workspace') }}</h2>
    <div v-if="workspaceCards.length || ownCards.length" class="grid items-start gap-4 lg:grid-cols-2">
      <template v-if="admin">
        <IntegrationCard
          v-for="c in workspaceCards"
          :key="c.provider + 'w'"
          :card="c"
          :is-admin="true"
          :badge-override="c.provider === 'webhooks' ? webhookBadge(c) : keyed(c) && !staff ? plainBadge(c) : undefined"
          :line-override="c.provider === 'webhooks' ? webhookLine() : keyed(c) && !staff ? plainLine(c) : undefined"
        >
          <template v-if="keyed(c) && !staff">
            <CrmSettings v-if="c.provider === 'zoho'" :settings="data.crm_settings" :linked="c.state === 'connected'" @saved="(s: CrmSettingsData) => data && (data.crm_settings = s)" />
          </template>
          <template v-else-if="keyed(c)">
            <ClientForm :card="c" @saved="replace" />
            <RedirectUris
              :uris="c.redirect_uris"
              :heading="c.provider === 'google' ? __('Redirect addresses to register in Google Cloud') : __('Redirect address to register in Zoho')"
              :help="c.provider === 'google' ? __('Register all of them on the same OAuth client.') : undefined"
            />
            <p v-if="c.provider === 'zoho'" class="rounded-md border border-bc-warning-line bg-bc-warning-bg p-3 text-xs text-bc-warning-ink" data-testid="zoho-note">{{ __(ZOHO_NOTE) }}</p>
            <p v-if="c.notes && c.provider !== 'zoho'" class="text-xs text-ink-muted">{{ c.notes }}</p>
            <CrmSettings v-if="c.provider === 'zoho'" :settings="data.crm_settings" :linked="c.state === 'connected'" @saved="(s: CrmSettingsData) => data && (data.crm_settings = s)" />
          </template>
          <WebhooksPanel v-else-if="c.provider === 'webhooks'" @count="(n: number) => (webhookCount = n)" />
          <template v-if="c.provider === 'google' || c.provider === 'zoho'" #actions>
            <button v-if="canLink(c) && scopeOf(c) === 'workspace' && c.provider === 'zoho'" type="button" class="btn btn-primary max-lg:min-h-11" :disabled="busy === c.provider" data-testid="connect" @click="connect(c)">{{ __('Connect Zoho') }}</button>
            <template v-if="c.state === 'connected' || c.state === 'error'">
              <button type="button" class="btn btn-outline max-lg:min-h-11" :disabled="busy === c.provider" data-testid="test" @click="test(c)">{{ c.state === 'error' ? __('Test again') : __('Test') }}</button>
              <button type="button" class="btn btn-outline-danger max-lg:min-h-11" data-testid="disconnect" @click="disconnecting = c">{{ __('Disconnect') }}</button>
            </template>
          </template>
        </IntegrationCard>
      </template>
    </div>

    <h2 v-if="admin && ownCards.length" class="text-sm font-bold text-ink">{{ __('Your own accounts') }}</h2>
    <div v-if="ownCards.length" class="grid items-start gap-4 lg:grid-cols-2" data-testid="own-cards">
      <IntegrationCard v-for="c in ownCards" :key="c.provider + 'h'" :card="c" :is-admin="staff">
        <CalendarSelect
          v-if="(c.provider === 'google' || c.provider === 'zoho') && c.state === 'connected' && c.calendars?.length"
          :provider="c.provider"
          :calendars="c.calendars"
          @saved="replace"
        />
        <MailLine v-if="c.provider === 'google' && showMail" :mail="data.mail" :google-ready="googleReady" @changed="(m: MailState) => data && (data.mail = m)" />
        <template #actions>
          <button v-if="canLink(c) && c.provider !== 'jitsi'" type="button" class="btn btn-primary max-lg:min-h-11" :disabled="busy === c.provider" data-testid="connect" @click="connect(c)">
            {{ c.state === 'needs_reauth' ? __('Sign in again') : __('Connect {0}', [PROVIDER_NAME[c.provider] || c.provider]) }}
          </button>
          <template v-if="c.state === 'connected' || c.state === 'error'">
            <button type="button" class="btn btn-outline max-lg:min-h-11" :disabled="busy === c.provider" data-testid="test" @click="test(c)">{{ c.state === 'error' ? __('Test again') : __('Test') }}</button>
            <button type="button" class="btn btn-outline-danger max-lg:min-h-11" data-testid="disconnect" @click="disconnecting = c">{{ __('Disconnect') }}</button>
          </template>
        </template>
      </IntegrationCard>
    </div>

    <p v-if="!workspaceCards.length && !ownCards.length" class="py-6 text-sm text-ink-muted" data-testid="integrations-empty">{{ __('Nothing to set up yet.') }}</p>
  </div>

  <UiDialog :open="!!disconnecting" :title="__('Disconnect {0}?', [disconnecting ? PROVIDER_NAME[disconnecting.provider] || disconnecting.provider : ''])" size="sm" tone="danger" icon="lucide-unplug" role="alertdialog" data-testid="disconnect-dialog" @update:open="(v: boolean) => !v && (disconnecting = null)">
    <p class="text-sm text-ink-muted">{{ __('Bookings will stop being added to this calendar. Existing calendar events stay.') }}</p>
    <template #actions>
      <button type="button" class="btn btn-outline max-lg:min-h-11" @click="disconnecting = null">{{ __('Keep it') }}</button>
      <button type="button" class="btn btn-danger max-lg:min-h-11" :disabled="!!busy" data-testid="disconnect-confirm" @click="confirmDisconnect">{{ __('Disconnect') }}</button>
    </template>
  </UiDialog>
</template>
