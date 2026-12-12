<script setup lang="ts">
// Profile fields (ux spec 44 section 6.11, panel 1): photo (UiFileField; uploaded through Frappe's standard
// upload_file, public), display name, booking-link name (slug) and bio. The page wraps these in its UiForm and saves;
// each field carries the `name` the form's and the server's errors use (display_name, slug, bio). A new photo shows
// at once with "Not saved yet. Save to keep it." under it until the page saves (no toast, ux spec 44 section 10).
import { computed, ref } from 'vue'
import { UiAvatar, UiButton, UiFileField, UiInput, UiTextarea } from '@/components/ui'
import { __ } from '@/i18n'

export interface ProfileData {
  display_name: string
  slug: string
  photo: string
  bio: string
}
const model = defineModel<ProfileData>({ required: true })
const props = defineProps<{ savedPhoto?: string }>()

const uploading = ref(false)
const uploadError = ref('')
const pending = computed(() => props.savedPhoto !== undefined && (model.value.photo || '') !== (props.savedPhoto || ''))

function set<K extends keyof ProfileData>(k: K, v: ProfileData[K]) {
  model.value = { ...model.value, [k]: v }
}
async function onFile(f: File) {
  uploading.value = true
  uploadError.value = ''
  try {
    const fd = new FormData()
    fd.append('file', f, f.name)
    fd.append('is_private', '0')
    const headers: Record<string, string> = { Accept: 'application/json' }
    const csrf = (window as any).csrf_token
    if (csrf) headers['X-Frappe-CSRF-Token'] = csrf
    const r = await fetch('/api/method/upload_file', { method: 'POST', body: fd, headers, credentials: 'same-origin' })
    if (!r.ok) throw new Error(String(r.status))
    const url = (await r.json())?.message?.file_url
    if (!url) throw new Error('no url')
    set('photo', url)
  } catch {
    uploadError.value = __('Could not upload the photo. Try again.')
  } finally {
    uploading.value = false
  }
}
</script>

<template>
  <div class="grid gap-5" data-testid="profile-form">
    <div class="flex flex-wrap items-start gap-4">
      <UiAvatar :src="model.photo || undefined" :name="model.display_name || __('Your photo')" size="xl" :data-testid="model.photo ? 'photo-img' : undefined" />
      <div class="grid min-w-0 flex-1 gap-1">
        <p class="text-sm font-medium text-ink">{{ __('Your photo') }}</p>
        <UiFileField
          :label="model.photo ? __('Change photo') : __('Upload photo')"
          :file-label="__('Photo file')"
          :loading="uploading"
          :loading-text="__('Uploading')"
          :help="__('Choose a PNG, JPG or GIF image under 2 MB.')"
          :error="uploadError"
          data-testid="photo-choose"
          input-testid="photo-file"
          @select="onFile"
          @reject="uploadError = ''"
        >
          <UiButton v-if="model.photo" :label="__('Remove')" data-testid="photo-remove" @click="set('photo', '')" />
        </UiFileField>
        <p v-if="pending" role="status" class="text-sm text-ink-2" data-testid="photo-pending">{{ __('Not saved yet. Save to keep it.') }}</p>
      </div>
    </div>
    <div class="grid gap-4 sm:grid-cols-2">
      <UiInput
        :model-value="model.display_name"
        name="display_name"
        :label="__('Display name')"
        :help="__('Shown on your booking page.')"
        maxlength="100"
        autocomplete="name"
        data-testid="f-display-name"
        @update:model-value="set('display_name', $event)"
      />
      <UiInput
        :model-value="model.slug"
        name="slug"
        :label="__('Booking link name')"
        :help="__('Used in your link: /book/h/{0}', [model.slug || 'your-name'])"
        maxlength="60"
        autocapitalize="none"
        spellcheck="false"
        data-testid="f-slug"
        @update:model-value="set('slug', $event.toLowerCase())"
      />
    </div>
    <UiTextarea
      :model-value="model.bio"
      name="bio"
      :label="__('Bio')"
      optional
      :rows="3"
      maxlength="500"
      data-testid="f-bio"
      @update:model-value="set('bio', $event)"
    />
  </div>
</template>
