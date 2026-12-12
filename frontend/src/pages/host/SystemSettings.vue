<script setup lang="ts">
// Settings > System (owner, 12 Dec 2026: "move it, and only System Managers"). What before could only be changed in
// Desk, now here and for Benchpress staff (System Manager) only: the router and the dialog hide it from everyone else,
// and every system.* method answers 403 to them.
//   - Bot check: Cloudflare Turnstile site key and secret key. The secret is write-only (the server only says whether one
//     is stored); "Turn off" removes both.
//   - Video meetings: the Jitsi server.
//   - Booking requests: hours before an unanswered request expires.
//   - Scheduler admins: who has the Scheduler Admin role; add by email (a new address gets an account and the
//     set-password email), remove the role (the account and its bookings stay). Before: Desk > User > Roles.
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import {
  UiAlertDialog,
  UiBadge,
  UiButton,
  UiDataState,
  UiForm,
  UiInput,
  UiLink,
  UiPanel,
  UiSkeleton,
  UiSwitch,
  UiVisuallyHidden,
  stateOf,
} from '@/components/ui'
import { __ } from '@/i18n'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'

interface System {
  jitsi_base_url: string
  pending_expiry_hours: number
  turnstile_site_key: string
  has_turnstile_secret: boolean
  bot_check_on: boolean
  /** login-agent: Website Settings, each saved on its own by its switch. */
  allow_signup?: boolean
  show_product_page?: boolean
}
interface Admin {
  user: string
  full_name: string
  email: string
  is_host: boolean
  signed_in: boolean
  is_you: boolean
}

const data = ref<System | null>(null)
const admins = ref<Admin[]>([])
const loading = ref(true)
const loadError = ref<unknown>(null)
const state = computed(() => stateOf({ loading: loading.value, data: data.value, error: loadError.value }))

const form = ref({ jitsi_base_url: '', pending_expiry_hours: '48', turnstile_site_key: '', turnstile_secret_key: '' })
const saving = ref(false)
const saveError = ref<unknown>(null)
const savedNote = ref('')

function fill(s: System) {
  data.value = s
  form.value = {
    jitsi_base_url: s.jitsi_base_url,
    pending_expiry_hours: String(s.pending_expiry_hours),
    turnstile_site_key: s.turnstile_site_key,
    turnstile_secret_key: '',
  }
}

async function load() {
  loading.value = true
  loadError.value = null
  try {
    const [s, a] = await Promise.all([api.get<System>('system.get_system_settings'), api.get<Admin[]>('system.list_admins')])
    fill(s)
    admins.value = a || []
  } catch (e) {
    loadError.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)

async function post(settings: Record<string, unknown>) {
  saveError.value = null
  savedNote.value = ''
  saving.value = true
  try {
    fill(await api.post<System>('system.save_system_settings', { settings }))
    savedNote.value = __('Saved')
  } catch (e) {
    saveError.value = e
  } finally {
    saving.value = false
  }
}
function save() {
  const f = form.value
  return post({
    jitsi_base_url: f.jitsi_base_url.trim(),
    pending_expiry_hours: f.pending_expiry_hours,
    turnstile_site_key: f.turnstile_site_key.trim(),
    turnstile_secret_key: f.turnstile_secret_key,
  })
}
const offOpen = ref(false)
async function turnOff() {
  await post({ clear_bot_check: true })
  offOpen.value = false
}
const secretHelp = computed(() =>
  [data.value?.has_turnstile_secret ? __('A secret key is saved. Type a new one only to replace it.') : '', __('It is never shown again after you save.')]
    .filter(Boolean)
    .join(' '),
)

// -- Sign-in and the site address (login-agent): two switches that save at once, without the form above.
//   allow_signup       Website Settings disable_signup (Frappe's own switch; off on a fresh site)
//   show_product_page  the product page at the site address for signed-out visitors (off on a fresh site)
type SwitchKey = 'allow_signup' | 'show_product_page'
const switching = ref<SwitchKey | ''>('')
const switchNote = ref('')
const switchError = ref('')
const siteAddress = window.location.host
async function flip(key: SwitchKey, value: boolean) {
  if (!data.value) return
  switchNote.value = ''
  switchError.value = ''
  switching.value = key
  try {
    const s = await api.post<System>('system.save_system_settings', { settings: { [key]: value } })
    data.value = { ...data.value, allow_signup: s.allow_signup, show_product_page: s.show_product_page }
    switchNote.value = __('Saved')
  } catch (e) {
    switchError.value = errorMessage(e)
  } finally {
    switching.value = ''
  }
}

// -- Scheduler admins
const newEmail = ref('')
const newName = ref('')
const adding = ref(false)
const addError = ref<unknown>(null)
const addNote = ref('')
async function addAdmin() {
  addError.value = null
  addNote.value = ''
  adding.value = true
  try {
    const out = await api.post<{ admins: Admin[]; welcome_mail_queued: boolean | null }>('system.add_admin', {
      email: newEmail.value.trim(),
      full_name: newName.value.trim(),
    })
    admins.value = out.admins
    addNote.value =
      out.welcome_mail_queued === null
        ? __('{0} is now a Scheduler Admin.', [newEmail.value.trim()])
        : out.welcome_mail_queued
          ? __('{0} is now a Scheduler Admin and gets an email to set a password.', [newEmail.value.trim()])
          : __('{0} is now a Scheduler Admin. No email could be sent: set up email first, then they can use Forgot password on the sign-in page.', [newEmail.value.trim()])
    newEmail.value = ''
    newName.value = ''
  } catch (e) {
    addError.value = e
  } finally {
    adding.value = false
  }
}
const removing = ref<Admin | null>(null)
const removeError = ref('')
const removeBusy = ref(false)
async function confirmRemove() {
  if (!removing.value) return
  removeError.value = ''
  removeBusy.value = true
  try {
    const out = await api.post<{ admins: Admin[] }>('system.remove_admin', { user: removing.value.user })
    admins.value = out.admins
    removing.value = null
  } catch (e) {
    removeError.value = errorMessage(e)
  } finally {
    removeBusy.value = false
  }
}
const removeOpen = computed({
  get: () => !!removing.value,
  set: (v: boolean) => {
    if (!v) removing.value = null
  },
})
</script>

<template>
  <div data-testid="page-system">
    <PageHeader :title="__('System')" :subtitle="__('Site settings for Benchpress staff. Workspace admins do not see this section.')" />

    <UiDataState :state="state" :label="__('System settings')" data-testid="system-state" @retry="load">
      <template #loading>
        <UiVisuallyHidden>{{ __('Loading {0}', [__('System')]) }}</UiVisuallyHidden>
        <div class="grid max-w-[45rem] gap-6" aria-hidden="true">
          <UiSkeleton v-for="n in 3" :key="n" :rows="1" height="h-36" :delay="1000" :announce="false" />
        </div>
      </template>

      <div v-if="data" class="grid max-w-[45rem] gap-6">
        <UiForm :server-error="saveError" :summary="false" class="grid gap-6" autocomplete="off" data-testid="system-form" @submit="save">
          <UiPanel :title="__('Bot check')">
            <template #actions>
              <UiBadge
                :tone="data?.bot_check_on ? 'success' : 'neutral'"
                :label="data?.bot_check_on ? __('On') : __('Off')"
                data-testid="bot-check-state"
              />
            </template>
            <div class="grid gap-5">
              <p class="text-sm text-ink-2">
                {{ __('Cloudflare Turnstile asks booking pages to prove a person is booking, without a puzzle. With both keys saved it is on for every booking page.') }}
                <UiLink href="https://developers.cloudflare.com/turnstile/get-started/" external>{{ __('How to get the keys') }}</UiLink>
              </p>
              <div class="grid gap-5 sm:grid-cols-2">
                <UiInput v-model="form.turnstile_site_key" name="turnstile_site_key" :label="__('Site key')" spellcheck="false" autocomplete="off" data-testid="f-turnstile-site" />
                <UiInput
                  v-model="form.turnstile_secret_key"
                  name="turnstile_secret_key"
                  type="password"
                  :label="__('Secret key')"
                  :optional="!!data?.has_turnstile_secret"
                  :help="secretHelp"
                  spellcheck="false"
                  autocomplete="new-password"
                  data-testid="f-turnstile-secret"
                />
              </div>
              <div v-if="data?.bot_check_on">
                <UiButton size="sm" :label="__('Turn off the bot check')" data-testid="bot-check-off" @click="offOpen = true" />
              </div>
            </div>
          </UiPanel>

          <UiPanel :title="__('Video meetings')">
            <UiInput
              v-model="form.jitsi_base_url"
              name="jitsi_base_url"
              :label="__('Jitsi server')"
              :help="__('Jitsi video links are made on this server. https://meet.jit.si is the free public one; use your own for meetings that stay in your company.')"
              spellcheck="false"
              data-testid="f-jitsi"
            />
          </UiPanel>

          <UiPanel :title="__('Booking requests')">
            <UiInput
              v-model="form.pending_expiry_hours"
              name="pending_expiry_hours"
              :label="__('A request expires after')"
              :suffix="__('hours')"
              inputmode="numeric"
              class="max-w-60 tabular-nums"
              :help="__('For event types that need the host to accept. A request nobody accepts or declines in time expires, and its time is free again. 1 to 720 hours.')"
              data-testid="f-expiry"
            />
          </UiPanel>

          <div class="flex flex-wrap items-center gap-3">
            <UiButton type="submit" variant="primary" :label="__('Save')" :loading="saving && !offOpen" data-testid="system-save" />
            <p v-if="savedNote" role="status" class="text-sm text-ink-2" data-testid="system-saved">{{ savedNote }}</p>
          </div>
        </UiForm>

        <UiPanel :title="__('Sign-in and the site address')" data-testid="access-panel">
          <div class="grid gap-5">
            <UiSwitch
              :model-value="!!data?.allow_signup"
              :disabled="!!switching"
              :label="__('Allow people to create an account')"
              :help="__('People can then create an account on the sign-in page with their email. A new account cannot open Scheduler: it sees a page that says a Scheduler admin in the workspace gives access. Off: people join only by invite.')"
              data-testid="sw-signup"
              @update:model-value="(v: boolean) => flip('allow_signup', v)"
            />
            <UiSwitch
              :model-value="!!data?.show_product_page"
              :disabled="!!switching"
              :label="__('Show the product page at the site address')"
              :help="__('Visitors who are not signed in then see the Benchpress Scheduler product page at {0}, with a Sign in link. Off: they see the sign-in page. Signed-in people always open Scheduler.', [siteAddress])"
              data-testid="sw-product"
              @update:model-value="(v: boolean) => flip('show_product_page', v)"
            />
            <p class="text-sm text-ink-2" :class="switchNote ? '' : 'sr-only'" role="status" data-testid="switch-saved">{{ switchNote }}</p>
            <p v-if="switchError" role="alert" class="text-sm font-medium text-danger" data-testid="switch-error">{{ switchError }}</p>
          </div>
        </UiPanel>

        <UiPanel :title="__('Scheduler admins')" data-testid="admins-panel">
          <div class="grid gap-5">
            <p class="text-sm text-ink-2">
              {{ __('Scheduler admins run the workspace: branding, people, teams, event types and assignment rules. They never see this section.') }}
            </p>
            <p v-if="!admins.length" class="text-sm text-ink" data-testid="admins-empty">{{ __('No Scheduler admin yet. Add the first one below.') }}</p>
            <ul v-else class="-my-2.5 divide-y divide-line" data-testid="admins-list">
              <li v-for="a in admins" :key="a.user" class="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5" :data-testid="'admin-' + a.user">
                <div class="min-w-0 flex-[1_1_14rem] text-sm">
                  <p class="truncate font-medium text-ink">
                    {{ a.full_name }}<span v-if="a.is_you" class="ms-1 font-normal text-ink-2">{{ __('(you)') }}</span>
                  </p>
                  <p class="truncate text-ink-2">{{ a.email }}</p>
                </div>
                <UiBadge v-if="a.is_host" tone="neutral" :label="__('Also a host')" />
                <UiBadge v-if="!a.signed_in" tone="warning" :label="__('Not signed in yet')" />
                <UiButton size="sm" variant="quiet" :label="__('Remove')" :aria-label="__('Remove {0} as Scheduler admin', [a.full_name])" :data-testid="'admin-remove-' + a.user" @click="removing = a" />
              </li>
            </ul>

            <UiForm :server-error="addError" :summary="false" class="grid gap-4 border-t border-line pt-5" autocomplete="off" data-testid="admin-add-form" @submit="addAdmin">
              <h3 class="text-sm font-semibold text-ink">{{ __('Add a Scheduler admin') }}</h3>
              <div class="grid gap-4 sm:grid-cols-2">
                <UiInput v-model="newEmail" name="email" type="email" :label="__('Email address')" spellcheck="false" data-testid="admin-add-email" />
                <UiInput
                  v-model="newName"
                  name="full_name"
                  :label="__('Full name')"
                  optional
                  :help="__('Needed only for someone who has no account yet.')"
                  data-testid="admin-add-name"
                />
              </div>
              <div class="flex flex-wrap items-center gap-3">
                <UiButton type="submit" :label="__('Add admin')" :loading="adding" data-testid="admin-add" />
                <p v-if="addNote" role="status" class="text-sm text-ink-2" data-testid="admin-added">{{ addNote }}</p>
              </div>
            </UiForm>
          </div>
        </UiPanel>
      </div>
    </UiDataState>

    <UiAlertDialog
      v-model:open="offOpen"
      :title="__('Turn off the bot check?')"
      :description="__('Both keys are removed. Booking pages then rely on the rate limits and the hidden form field only.')"
      :confirm-label="__('Turn off')"
      :cancel-label="__('Keep it on')"
      :loading="saving && offOpen"
      confirm-testid="bot-check-off-confirm"
      data-testid="bot-check-off-dialog"
      @confirm="turnOff"
    />
    <UiAlertDialog
      v-model:open="removeOpen"
      :title="__('Remove {0} as Scheduler admin?', [removing?.full_name || ''])"
      :description="__('They can no longer change workspace settings. Their account, host profile and bookings stay.')"
      :confirm-label="__('Remove')"
      :cancel-label="__('Keep')"
      :loading="removeBusy"
      confirm-testid="admin-remove-confirm"
      data-testid="admin-remove-dialog"
      @confirm="confirmRemove"
    >
      <p v-if="removeError" role="alert" class="text-sm font-medium text-danger">{{ removeError }}</p>
    </UiAlertDialog>
  </div>
</template>
