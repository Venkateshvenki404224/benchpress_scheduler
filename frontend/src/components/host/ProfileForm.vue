<script setup lang="ts">
// Profile fields: display name, photo (uploaded through Frappe's standard upload_file, public), bio, booking-link
// slug. The slug error ("taken" / "reserved") comes from the server and is shown on the field.
import { ref } from 'vue'
import { UiInput } from '@/components/ui'
import { __ } from '@/i18n'
import { toast } from '@/lib/toast'

export interface ProfileData {
  display_name: string
  slug: string
  photo: string
  bio: string
}
const model = defineModel<ProfileData>({ required: true })
defineProps<{ errors?: Partial<Record<keyof ProfileData, string>> }>()

const uploading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

function set<K extends keyof ProfileData>(k: K, v: ProfileData[K]) {
  model.value = { ...model.value, [k]: v }
}
async function onFile(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (!f) return
  if (!/^image\/(png|jpe?g|webp|gif)$/.test(f.type) || f.size > 2 * 1024 * 1024) {
    toast.error(__('Choose a PNG, JPG or WebP image under 2 MB.'))
    return
  }
  uploading.value = true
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
    toast.success(__('Photo uploaded. Save to keep it.'))
  } catch {
    toast.error(__('Could not upload the photo. Try again.'))
  } finally {
    uploading.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}
</script>

<template>
  <div class="grid gap-4" data-testid="profile-form">
    <div class="flex items-center gap-4">
      <img v-if="model.photo" :src="model.photo" :alt="__('Your photo')" class="size-16 rounded-full border border-line object-cover" data-testid="photo-img" />
      <span v-else class="flex size-16 items-center justify-center rounded-full bg-subtle text-ink-muted" aria-hidden="true"><span class="lucide-user size-7"></span></span>
      <div class="flex flex-wrap gap-2">
        <button type="button" class="btn btn-outline btn-sm min-h-11" :disabled="uploading" data-testid="photo-choose" @click="fileInput?.click()">
          {{ uploading ? __('Uploading') : model.photo ? __('Change photo') : __('Upload photo') }}
        </button>
        <button v-if="model.photo" type="button" class="btn btn-outline btn-sm min-h-11" data-testid="photo-remove" @click="set('photo', '')">{{ __('Remove') }}</button>
        <input ref="fileInput" type="file" accept="image/png,image/jpeg,image/webp,image/gif" class="sr-only" tabindex="-1" :aria-label="__('Photo file')" data-testid="photo-file" @change="onFile" />
      </div>
    </div>
    <div class="grid gap-3 sm:grid-cols-2">
      <UiInput :model-value="model.display_name" :label="__('Display name')" :error="errors?.display_name" maxlength="100" data-testid="f-display-name" @update:model-value="set('display_name', $event)" />
      <UiInput :model-value="model.slug" :label="__('Booking link name')" :help="__('Used in your link: /book/h/{0}', [model.slug || 'your-name'])" :error="errors?.slug" maxlength="60" autocapitalize="none" data-testid="f-slug" @update:model-value="set('slug', $event.toLowerCase())" />
    </div>
    <div :class="errors?.bio ? 'has-error' : ''">
      <label for="pf-bio" class="form-label">{{ __('Bio') }}</label>
      <textarea id="pf-bio" :value="model.bio" rows="3" maxlength="500" class="form-input" data-testid="f-bio" @input="set('bio', ($event.target as HTMLTextAreaElement).value)"></textarea>
      <p class="form-help">{{ __('Shown on your booking page.') }}</p>
      <p v-if="errors?.bio" class="form-error">{{ errors.bio }}</p>
    </div>
  </div>
</template>
