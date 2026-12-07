<script setup lang="ts">
// Team detail (plan 4.1, T-31): members with the manager flag, TeamCounts with the published rule.
// Edit shows only for a manager or an admin (server: can_manage). A manager edits the name and description; only an
// admin adds or removes members and sets the manager flag (SEC-03: the server refuses member changes from a manager).
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import TeamCounts from '@/components/host/TeamCounts.vue'
import { UiBadge, UiButton, UiCheckbox, UiDialog, UiInput, UiPanel, UiSelect, toast } from '@/components/ui'
import { api } from '@/api'
import { __ } from '@/i18n'
import { errorMessage } from '@/lib/errors'
import { isAdmin } from '@/stores/session'

interface Member { host: string; display_name: string; is_manager: number }
interface Team { name: string; title: string; slug: string; description?: string; can_manage?: boolean; members: Member[] }

const route = useRoute()
const name = computed(() => String(route.params.name || ''))
const team = ref<Team | null>(null)
const loading = ref(true)
const error = ref<any>(null)
const forbidden = computed(() => error.value?.status === 403 || error.value?.status === 404)
const canEdit = computed(() => !!team.value && (isAdmin() || !!team.value.can_manage))
const canEditMembers = computed(() => isAdmin())
const counts = ref<InstanceType<typeof TeamCounts> | null>(null)

const editing = ref(false)
const saving = ref(false)
const saveError = ref('')
const form = ref<{ title: string; description: string; members: Member[] }>({ title: '', description: '', members: [] })
const picker = ref<{ label: string; value: string }[]>([])
const addHost = ref<string | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    team.value = await api.get<Team>('host.get_team', { name: name.value })
  } catch (e) {
    error.value = e
    team.value = null
  } finally {
    loading.value = false
  }
}

async function openEdit() {
  if (!team.value) return
  form.value = {
    title: team.value.title,
    description: team.value.description || '',
    members: team.value.members.map((m) => ({ ...m })),
  }
  saveError.value = ''
  addHost.value = null
  editing.value = true
  if (!canEditMembers.value) return
  try {
    const hosts = await api.get<{ name: string; display_name: string }[]>('host.list_hosts_for_picker', {})
    picker.value = (hosts || []).map((h) => ({ label: h.display_name || h.name, value: h.name }))
  } catch {
    picker.value = []
  }
}

const addable = computed(() => picker.value.filter((h) => !form.value.members.some((m) => m.host === h.value)))
watch(addHost, (v) => {
  if (!v) return
  const h = picker.value.find((p) => p.value === v)
  form.value.members.push({ host: v, display_name: h?.label || v, is_manager: 0 })
  addHost.value = null
})

async function save() {
  if (!form.value.title.trim()) {
    saveError.value = __('Give the team a name.')
    return
  }
  saving.value = true
  saveError.value = ''
  try {
    team.value = await api.post<Team>('host.save_team', {
      team: {
        name: name.value,
        title: form.value.title.trim(),
        description: form.value.description,
        ...(canEditMembers.value ? { members: form.value.members.map((m) => ({ host: m.host, is_manager: m.is_manager ? 1 : 0 })) } : {}),
      },
    })
    editing.value = false
    toast.success(__('Team saved.'))
    counts.value?.reload()
  } catch (e) {
    saveError.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}

onMounted(load)
watch(name, load)
</script>

<template>
  <PageHeader :title="team?.title || __('Team')" :back="{ label: __('Teams'), to: '/teams', testid: 'back-teams' }">
    <template v-if="canEdit" #actions>
      <UiButton variant="outline" data-testid="team-edit" @click="openEdit">{{ __('Edit') }}</UiButton>
    </template>
  </PageHeader>
  <StateMessage v-if="loading" state="loading" :rows="4" />
  <StateMessage v-else-if="forbidden" state="empty" :message="__('Not allowed: you are not a member of this team.')" data-testid="team-forbidden" />
  <StateMessage v-else-if="error" state="error" :error="error" @retry="load" />
  <div v-else-if="team" class="grid gap-4 xl:grid-cols-2">
    <UiPanel :title="__('Members')" data-testid="team-members">
      <p v-if="team.description" class="mb-3 text-sm text-ink-muted">{{ team.description }}</p>
      <StateMessage v-if="!team.members.length" state="empty" :message="__('This team has no members yet.')" />
      <ul v-else class="divide-y divide-line">
        <li v-for="m in team.members" :key="m.host" class="flex items-center justify-between gap-3 py-2" :data-testid="'member-' + m.host">
          <span class="font-semibold text-ink">{{ m.display_name || m.host }}</span>
          <UiBadge v-if="m.is_manager" tone="soft-primary">{{ __('Manager') }}</UiBadge>
          <UiBadge v-else>{{ __('Member') }}</UiBadge>
        </li>
      </ul>
    </UiPanel>
    <TeamCounts ref="counts" :team="team.name" />
  </div>

  <UiDialog :open="editing" :title="__('Edit team')" size="md" data-testid="team-edit-dialog" @update:open="(v) => (editing = v)">
    <div class="space-y-3">
      <UiInput v-model="form.title" :label="__('Team name')" maxlength="140" data-testid="team-title" />
      <div>
        <label for="team-desc" class="form-label">{{ __('Description') }}</label>
        <textarea id="team-desc" v-model="form.description" rows="2" maxlength="500" class="form-input"></textarea>
      </div>
      <div v-if="!canEditMembers" data-testid="team-members-readonly">
        <p class="form-label">{{ __('Members') }}</p>
        <ul class="divide-y divide-line">
          <li v-for="m in form.members" :key="m.host" class="flex items-center justify-between gap-3 py-2">
            <span class="text-sm font-semibold text-ink">{{ m.display_name || m.host }}</span>
            <UiBadge v-if="m.is_manager" tone="soft-primary">{{ __('Manager') }}</UiBadge>
            <UiBadge v-else>{{ __('Member') }}</UiBadge>
          </li>
        </ul>
        <p class="mt-2 text-sm text-ink-muted" data-testid="team-members-note">{{ __('Only an admin can add or remove members or change who is a manager.') }}</p>
      </div>
      <div v-else>
        <p class="form-label">{{ __('Members') }}</p>
        <ul class="divide-y divide-line">
          <li v-for="(m, i) in form.members" :key="m.host" class="flex items-center justify-between gap-3 py-2">
            <span class="text-sm font-semibold text-ink">{{ m.display_name || m.host }}</span>
            <span class="flex items-center gap-3">
              <UiCheckbox :model-value="!!m.is_manager" :label="__('Manager')" @update:model-value="(v) => (m.is_manager = v ? 1 : 0)" />
              <UiButton variant="outline-danger" size="sm" @click="form.members.splice(i, 1)">{{ __('Remove') }}</UiButton>
            </span>
          </li>
        </ul>
        <UiSelect v-if="addable.length" v-model="addHost" :options="addable" :placeholder="__('Add a member')" :label="__('Add a member')" class="mt-2" />
      </div>
      <p v-if="saveError" role="alert" class="text-sm font-semibold text-bc-danger-ink">{{ saveError }}</p>
    </div>
    <template #actions>
      <UiButton variant="outline" @click="editing = false">{{ __('Cancel') }}</UiButton>
      <UiButton variant="primary" :loading="saving" data-testid="team-save" @click="save">{{ __('Save') }}</UiButton>
    </template>
  </UiDialog>
</template>
