<script setup lang="ts">
// Settings > Email (owner, 12 Dec 2026: "I don't want anybody to visit the desk. All the configuration should happen
// from the UI itself."). The workspace's outgoing email account, which sends every booking confirmation, reminder and
// host invitation. Before, Benchpress staff added it in Desk's Email Account form.
//
// Server: integrations.get_outgoing_email / save_outgoing_email / send_test_email (Frappe's own Email Account; saving
// makes Frappe sign in to the mail server, a refusal names the fields and saves nothing). Benchpress staff (System
// Manager) edit it, like the Google and Zoho keys (D-06); a Scheduler admin sees the address and what to ask for. The
// password is write-only: the server only says whether one is stored.
// A provider choice fills the server, port and security; each provider links to its own page on app passwords.
import { computed, onMounted, ref } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import {
  UiButton,
  UiDataState,
  UiForm,
  UiInput,
  UiLink,
  UiPanel,
  UiSelect,
  UiSkeleton,
  UiSwitch,
  UiVisuallyHidden,
  stateOf,
} from '@/components/ui'
import { __, plural } from '@/i18n'
import { api } from '@/api'
import { errorMessage } from '@/lib/errors'
import { session } from '@/stores/session'

type Security = 'starttls' | 'ssl' | 'none'
interface Account {
  sender_name: string
  email_id: string
  smtp_server?: string
  smtp_port?: number | null
  security?: Security
  login_id?: string
  no_auth?: boolean
  has_password?: boolean
}
interface Outgoing {
  state: 'not_set_up' | 'ready' | 'oauth' | 'site_config'
  editable: boolean
  can_edit: boolean
  account: Account | null
  mail_waiting: number
  mail_failed_7d: number
}

interface Provider {
  value: string
  label: string
  server: string
  port: number
  security: Security
  /** How to get the password the server accepts (an app password for most providers). */
  help?: string
  link?: string
  linkLabel?: string
}
const PROVIDERS: Provider[] = [
  {
    value: 'google',
    label: 'Google Workspace or Gmail',
    server: 'smtp.gmail.com',
    port: 587,
    security: 'starttls',
    help: 'Use an app password, not the account password. It needs 2-Step Verification on the account.',
    link: 'https://support.google.com/accounts/answer/185833',
    linkLabel: 'How to create an app password',
  },
  {
    value: 'microsoft',
    label: 'Microsoft 365 or Outlook',
    server: 'smtp.office365.com',
    port: 587,
    security: 'starttls',
    help: 'SMTP sign-in (SMTP AUTH) must be turned on for this mailbox in Microsoft 365.',
    link: 'https://learn.microsoft.com/exchange/clients-and-mobile-in-exchange-online/authenticated-client-smtp-submission',
    linkLabel: 'How to turn on SMTP sign-in',
  },
  {
    value: 'zoho',
    label: 'Zoho Mail',
    server: 'smtp.zoho.com',
    port: 587,
    security: 'starttls',
    help: 'Use smtp.zoho.in for accounts in India and smtp.zoho.eu for Europe. With two-factor sign-in, use an app password.',
    link: 'https://www.zoho.com/mail/help/zoho-smtp.html',
    linkLabel: 'Zoho Mail SMTP settings',
  },
  {
    value: 'ses',
    label: 'Amazon SES',
    server: 'email-smtp.us-east-1.amazonaws.com',
    port: 587,
    security: 'starttls',
    help: 'Use your SES region in the server name, and the SMTP user name and password from the SES console.',
    link: 'https://docs.aws.amazon.com/ses/latest/dg/smtp-credentials.html',
    linkLabel: 'How to get SES SMTP credentials',
  },
  { value: 'other', label: 'Another mail server', server: '', port: 587, security: 'starttls' },
]
const providerOptions = PROVIDERS.map((p) => ({ value: p.value, label: __(p.label) }))
const securityOptions = [
  { value: 'starttls', label: __('STARTTLS (usually port 587)') },
  { value: 'ssl', label: __('SSL/TLS (usually port 465)') },
  { value: 'none', label: __('None (only inside a private network)') },
]

const data = ref<Outgoing | null>(null)
const loading = ref(true)
const loadError = ref<unknown>(null)
const state = computed(() => stateOf({ loading: loading.value, data: data.value, error: loadError.value }))

const provider = ref('other')
const form = ref({ email_id: '', sender_name: '', smtp_server: '', smtp_port: '587', security: 'starttls' as Security, login_id: '', password: '', no_auth: false })
const saving = ref(false)
const saveError = ref<unknown>(null)
const formError = ref('')
const savedNote = ref('')

const testTo = ref('')
const testing = ref(false)
const testResult = ref<{ ok: boolean; text: string } | null>(null)

const current = computed(() => PROVIDERS.find((p) => p.value === provider.value) || PROVIDERS[PROVIDERS.length - 1])
const ready = computed(() => data.value?.state === 'ready' || data.value?.state === 'oauth' || data.value?.state === 'site_config')
const editable = computed(() => !!data.value?.can_edit && (data.value.state === 'not_set_up' || data.value.state === 'ready'))
const hasPassword = computed(() => !!data.value?.account?.has_password)

function guessProvider(server: string): string {
  const s = server.toLowerCase()
  if (s === 'smtp.gmail.com') return 'google'
  if (s === 'smtp.office365.com' || s === 'smtp-mail.outlook.com') return 'microsoft'
  if (s.startsWith('smtp.zoho.')) return 'zoho'
  if (s.startsWith('email-smtp.') && s.endsWith('.amazonaws.com')) return 'ses'
  return 'other'
}

function fill(out: Outgoing) {
  data.value = out
  const a = out.account
  form.value = {
    email_id: a?.email_id || '',
    sender_name: a?.sender_name || '',
    smtp_server: a?.smtp_server || '',
    smtp_port: a?.smtp_port ? String(a.smtp_port) : '587',
    security: a?.security || 'starttls',
    login_id: a?.login_id || '',
    password: '',
    no_auth: !!a?.no_auth,
  }
  provider.value = a?.smtp_server ? guessProvider(a.smtp_server) : 'google'
  if (!a?.smtp_server) pickProvider('google')
}

async function load() {
  loading.value = true
  loadError.value = null
  try {
    fill(await api.get<Outgoing>('integrations.get_outgoing_email'))
  } catch (e) {
    loadError.value = e
  } finally {
    loading.value = false
  }
}
onMounted(() => {
  testTo.value = session.user && session.user.includes('@') ? session.user : ''
  load()
})

function pickProvider(value: unknown) {
  provider.value = String(value)
  const p = current.value
  if (p.value === 'other') return
  form.value.smtp_server = p.server
  form.value.smtp_port = String(p.port)
  form.value.security = p.security
  form.value.no_auth = false
}

async function save() {
  saveError.value = null
  formError.value = ''
  savedNote.value = ''
  testResult.value = null
  saving.value = true
  try {
    const f = form.value
    const out = await api.post<Outgoing>('integrations.save_outgoing_email', {
      account: {
        email_id: f.email_id.trim(),
        sender_name: f.sender_name.trim(),
        smtp_server: f.smtp_server.trim(),
        smtp_port: Number(f.smtp_port),
        security: f.security,
        login_id: f.login_id.trim(),
        password: f.password,
        no_auth: f.no_auth,
      },
    })
    fill(out)
    savedNote.value = __('Saved. The mail server accepted the sign-in.')
  } catch (e) {
    const fields = (e as { data?: { fields?: unknown } })?.data?.fields
    if (Array.isArray(fields) && fields.length) saveError.value = e
    else formError.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}

async function sendTest() {
  testResult.value = null
  testing.value = true
  try {
    const out = await api.post<{ to: string }>('integrations.send_test_email', { to: testTo.value.trim() })
    testResult.value = { ok: true, text: __('Sent to {0}. If it is not in the inbox in a few minutes, look in the spam folder.', [out.to]) }
  } catch (e) {
    testResult.value = { ok: false, text: errorMessage(e) }
  } finally {
    testing.value = false
  }
}

const statusLine = computed(() => {
  const d = data.value
  if (!d) return ''
  const a = d.account
  if (d.state === 'not_set_up') return __('No email account yet. No booking confirmations, reminders or invitations are sent.')
  const who = a?.sender_name ? `${a.sender_name} <${a.email_id}>` : a?.email_id || ''
  if (d.state === 'oauth') return __('Mail goes out from {0}, which signs in with Google. To use another account, disconnect it in Calendars and apps first.', [who])
  if (d.state === 'site_config') return __("Mail goes out through the mail server set in this site's configuration file.")
  return __('Mail goes out from {0}.', [who])
})
const waitingLine = computed(() => {
  const d = data.value
  if (!d) return ''
  const parts: string[] = []
  if (d.mail_waiting) parts.push(plural(d.mail_waiting, '{0} email is waiting and goes out once email works.', '{0} emails are waiting and go out once email works.'))
  if (d.mail_failed_7d) parts.push(plural(d.mail_failed_7d, '{0} booking email failed in the last 7 days.', '{0} booking emails failed in the last 7 days.'))
  return parts.join(' ')
})
const passwordHelp = computed(() =>
  [hasPassword.value ? __('A password is saved. Type a new one only to replace it.') : '', __('It is never shown again after you save.')].filter(Boolean).join(' '),
)
</script>

<template>
  <div data-testid="page-email">
    <PageHeader :title="__('Email')" :subtitle="__('The account booking confirmations, reminders and host invitations are sent from.')" />

    <UiDataState :state="state" :label="__('Email settings')" data-testid="email-state" @retry="load">
      <template #loading>
        <UiVisuallyHidden>{{ __('Loading {0}', [__('Email')]) }}</UiVisuallyHidden>
        <div class="grid max-w-[45rem] gap-6" aria-hidden="true">
          <UiSkeleton :rows="1" height="h-24" :delay="1000" :announce="false" />
          <UiSkeleton :rows="1" height="h-72" :delay="1000" :announce="false" />
        </div>
      </template>

      <div v-if="data" class="grid max-w-[45rem] gap-6">
        <div role="status" class="flex items-start gap-3 rounded-surface bg-sunk p-4 text-sm" data-testid="email-status" :data-ready="ready ? '1' : '0'">
          <span class="mt-0.5 size-4 shrink-0" :class="ready ? 'lucide-circle-check text-ok' : 'lucide-triangle-alert text-warn'" aria-hidden="true"></span>
          <div class="min-w-0 flex-1">
            <p class="break-words font-medium text-ink">{{ statusLine }}</p>
            <p v-if="waitingLine" class="mt-1 text-ink-2" data-testid="email-waiting">{{ waitingLine }}</p>
          </div>
        </div>

        <!-- A Scheduler admin: who sets it up and what to ask for -->
        <p v-if="!data.can_edit && data.state === 'not_set_up'" class="text-sm text-ink-2" data-testid="email-ask">
          {{ __('Benchpress support sets up the sending account. Ask them to add one in Settings, Email, and tell them the address mail should come from.') }}
        </p>

        <UiForm v-if="editable" :server-error="saveError" :summary="false" class="grid gap-6" autocomplete="off" data-testid="email-form" @submit="save">
          <UiPanel :title="__('Sending account')">
            <div class="grid gap-5">
              <div class="grid gap-5 sm:grid-cols-2">
                <UiInput
                  v-model="form.email_id"
                  name="email_id"
                  type="email"
                  :label="__('Email address')"
                  :help="__('Mail is sent from this address. Replies go to the host of the booking.')"
                  autocomplete="off"
                  spellcheck="false"
                  data-testid="email-address"
                />
                <UiInput
                  v-model="form.sender_name"
                  name="sender_name"
                  :label="__('Sender name')"
                  :help="__('Shown as the sender of invitations and other workspace mail, for example your company name.')"
                  data-testid="email-sender"
                />
              </div>
            </div>
          </UiPanel>

          <UiPanel :title="__('Mail server')">
            <div class="grid gap-5">
              <div class="grid gap-2">
                <UiSelect
                  :model-value="provider"
                  :options="providerOptions"
                  :label="__('Mail provider')"
                  :help="__('Fills in the server, port and security. You can still change them.')"
                  data-testid="email-provider"
                  @update:model-value="pickProvider"
                />
                <p v-if="current.help" class="text-sm text-ink-2" data-testid="email-provider-help">
                  {{ __(current.help) }}
                  <UiLink v-if="current.link" :href="current.link" external>{{ __(current.linkLabel || '') }}</UiLink>
                </p>
              </div>
              <div class="grid gap-5 sm:grid-cols-[minmax(0,1fr)_8rem]">
                <UiInput v-model="form.smtp_server" name="smtp_server" :label="__('Server')" spellcheck="false" autocomplete="off" data-testid="email-server" />
                <UiInput v-model="form.smtp_port" name="smtp_port" :label="__('Port')" inputmode="numeric" class="tabular-nums" data-testid="email-port" />
              </div>
              <UiSelect
                :model-value="form.security"
                :options="securityOptions"
                name="security"
                :label="__('Security')"
                data-testid="email-security"
                @update:model-value="(v) => (form.security = String(v) as Security)"
              />
              <UiSwitch
                v-model="form.no_auth"
                :label="__('The server needs no sign-in')"
                :help="__('Only for a relay inside your own network. Every public provider needs a sign-in.')"
                data-testid="email-no-auth"
              />
              <div v-if="!form.no_auth" class="grid gap-5 sm:grid-cols-2">
                <UiInput
                  v-model="form.login_id"
                  name="login_id"
                  :label="__('User name')"
                  optional
                  :help="__('Leave empty to sign in with the email address.')"
                  autocomplete="off"
                  spellcheck="false"
                  data-testid="email-login"
                />
                <UiInput
                  v-model="form.password"
                  name="password"
                  type="password"
                  :label="__('Password')"
                  :optional="hasPassword"
                  :help="passwordHelp"
                  autocomplete="new-password"
                  spellcheck="false"
                  data-testid="email-password"
                />
              </div>
            </div>
          </UiPanel>

          <p v-if="formError" role="alert" class="text-sm font-medium text-danger" data-testid="email-error">
            <span class="lucide-circle-alert me-1.5 inline-block size-4 align-[-3px]" aria-hidden="true"></span>{{ formError }}
          </p>
          <div class="flex flex-wrap items-center gap-3">
            <UiButton type="submit" variant="primary" :label="__('Save and check')" :loading="saving" data-testid="email-save" />
            <p v-if="savedNote" role="status" class="text-sm text-ink-2" data-testid="email-saved">{{ savedNote }}</p>
          </div>
        </UiForm>

        <UiPanel v-if="data.can_edit && ready" :title="__('Send a test email')" data-testid="email-test">
          <form class="grid gap-3" @submit.prevent="sendTest">
            <div class="flex flex-wrap items-end gap-3">
              <UiInput v-model="testTo" type="email" class="min-w-0 flex-1 basis-60" :label="__('Send to')" spellcheck="false" data-testid="email-test-to" />
              <UiButton type="submit" :label="__('Send test email')" :loading="testing" data-testid="email-test-send" />
            </div>
            <p
              v-if="testResult"
              :role="testResult.ok ? 'status' : 'alert'"
              class="text-sm"
              :class="testResult.ok ? 'text-ink-2' : 'font-medium text-danger'"
              data-testid="email-test-result"
            >
              {{ testResult.text }}
            </p>
          </form>
        </UiPanel>
      </div>
    </UiDataState>
  </div>
</template>
