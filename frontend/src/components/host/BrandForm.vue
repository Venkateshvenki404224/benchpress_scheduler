<script lang="ts">
export interface BrandData {
  organisation_name: string
  short_name: string
  logo: string
  logo_dark: string
  favicon: string
  primary_color: string
  accent_color: string
  email_footer_text: string
}

export const SWATCHES = ['#4361EE', '#805DCA', '#0F766E', '#00AB55', '#2196F3', '#E2A03F', '#E7515A', '#D6336C', '#3B4A5A']
const HEX = /^#[0-9A-Fa-f]{6}$/

/** True for exactly #RRGGBB (six hex digits, leading #). */
export function isHex(v: string): boolean {
  return HEX.test(String(v || '').trim())
}
/** Accepts "0f766e" or "#0F766E" while typing; returns '#' + the typed digits so far. */
export function typedHex(v: string): string {
  const d = String(v || '').replace(/[^0-9a-fA-F]/g, '').slice(0, 6)
  return '#' + d
}
</script>

<script setup lang="ts">
// Branding fields ("Make it yours"): names, logo / dark logo / favicon uploads (Frappe's standard upload_file, public
// files), primary and accent colour as swatches + a validated #RRGGBB field (never a native colour input), footer text.
import { ref } from 'vue'
import { UiInput, UiRadioGroup } from '@/components/ui'
import { __ } from '@/i18n'
import { toast } from '@/lib/toast'

const model = defineModel<BrandData>({ required: true })
defineProps<{ errors?: Partial<Record<keyof BrandData, string>> }>()

function set<K extends keyof BrandData>(k: K, v: BrandData[K]) {
  model.value = { ...model.value, [k]: v }
}

const IMAGE = /^image\/(png|jpe?g|webp|gif)$/
const ICON = /^image\/(png|jpe?g|webp|gif|x-icon|vnd\.microsoft\.icon)$/
const slots = [
  { key: 'logo' as const, label: () => __('Logo'), help: () => __('Shown in the header and on booking pages.'), icon: 'lucide-image', accept: 'image/png,image/jpeg,image/webp,image/gif', ok: IMAGE },
  { key: 'logo_dark' as const, label: () => __('Dark logo'), help: () => __('Used on dark backgrounds. Optional.'), icon: 'lucide-moon', accept: 'image/png,image/jpeg,image/webp,image/gif', ok: IMAGE },
  { key: 'favicon' as const, label: () => __('Favicon'), help: () => __('A small square image for the browser tab.'), icon: 'lucide-badge', accept: 'image/png,image/jpeg,image/webp,image/gif,image/x-icon', ok: ICON },
]
const uploading = ref<string | null>(null)
const inputs = ref<Record<string, HTMLInputElement | null>>({})

async function onFile(slot: (typeof slots)[number], e: Event) {
  const el = e.target as HTMLInputElement
  const f = el.files?.[0]
  if (!f) return
  if (!slot.ok.test(f.type) || f.size > 2 * 1024 * 1024) {
    toast.error(__('Choose a PNG, JPG or WebP image under 2 MB.'))
    el.value = ''
    return
  }
  uploading.value = slot.key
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
    set(slot.key, url)
    toast.success(__('Image uploaded. Save to keep it.'))
  } catch {
    toast.error(__('Could not upload the image. Try again.'))
  } finally {
    uploading.value = null
    el.value = ''
  }
}

const colours = [
  { key: 'primary_color' as const, label: () => __('Primary colour'), help: () => __('Buttons, selected times and links.') },
  { key: 'accent_color' as const, label: () => __('Accent colour'), help: () => __('Highlights and badges.') },
]
const swatchOptions = SWATCHES.map((hex) => ({ value: hex, label: hex }))
function colourError(key: 'primary_color' | 'accent_color'): string {
  const v = model.value[key]
  if (!v) return key === 'primary_color' ? __('Enter a colour as #RRGGBB, for example #0F766E.') : ''
  return isHex(v) ? '' : __('Enter a colour as #RRGGBB, for example #0F766E.')
}
function swatchValue(v: string): string | null {
  const up = String(v || '').toUpperCase()
  return SWATCHES.includes(up) ? up : null
}
</script>

<template>
  <div class="grid gap-6" data-testid="brand-form">
    <div class="grid gap-4 sm:grid-cols-2">
      <UiInput :model-value="model.organisation_name" :label="__('Organisation name')" :error="errors?.organisation_name" maxlength="80" data-testid="f-org-name" @update:model-value="set('organisation_name', $event)" />
      <UiInput :model-value="model.short_name" :label="__('Short name')" :help="__('Optional. Used in the sidebar and the browser tab.')" :error="errors?.short_name" maxlength="30" data-testid="f-short-name" @update:model-value="set('short_name', $event)" />
    </div>

    <div class="grid gap-4 sm:grid-cols-3">
      <div v-for="s in slots" :key="s.key" class="rounded-lg border border-line p-3" :data-testid="'slot-' + s.key">
        <p class="form-label">{{ s.label() }}</p>
        <div class="mb-2 flex h-16 items-center justify-center rounded-md bg-subtle" :class="s.key === 'logo_dark' ? '!bg-slate-800' : ''">
          <img v-if="model[s.key]" :src="model[s.key]" :alt="s.label()" class="max-h-12 max-w-full object-contain" :data-testid="'img-' + s.key" />
          <span v-else class="size-6 text-ink-faint" :class="s.icon" aria-hidden="true"></span>
        </div>
        <p class="form-help mb-2">{{ s.help() }}</p>
        <div class="flex flex-wrap gap-2">
          <button type="button" class="btn btn-outline btn-sm min-h-11" :disabled="uploading === s.key" :data-testid="'choose-' + s.key" @click="inputs[s.key]?.click()">
            {{ uploading === s.key ? __('Uploading') : model[s.key] ? __('Replace') : __('Upload') }}
          </button>
          <button v-if="model[s.key]" type="button" class="btn btn-outline btn-sm min-h-11" :data-testid="'remove-' + s.key" @click="set(s.key, '')">{{ __('Remove') }}</button>
          <input :ref="(el) => (inputs[s.key] = el as HTMLInputElement | null)" type="file" :accept="s.accept" class="sr-only" tabindex="-1" :aria-label="s.label() + ' ' + __('file')" :data-testid="'file-' + s.key" @change="onFile(s, $event)" />
        </div>
        <p v-if="errors?.[s.key]" class="form-error">{{ errors[s.key] }}</p>
      </div>
    </div>

    <div class="grid gap-5 sm:grid-cols-2">
      <div v-for="c in colours" :key="c.key" :data-testid="'colour-' + c.key">
        <UiRadioGroup :model-value="swatchValue(model[c.key])" :options="swatchOptions" variant="swatches" :label="c.label()" :help="c.help()" @update:model-value="(v) => v && set(c.key, v)" />
        <div class="mt-2 flex items-start gap-2">
          <span class="mt-1.5 size-8 shrink-0 rounded-md border border-line" :style="{ backgroundColor: isHex(model[c.key]) ? model[c.key] : 'transparent' }" aria-hidden="true"></span>
          <UiInput
            class="w-40"
            :model-value="model[c.key]"
            :label="c.label() + ' (#RRGGBB)'"
            hide-label
            :error="errors?.[c.key] || colourError(c.key)"
            maxlength="7"
            autocapitalize="characters"
            spellcheck="false"
            placeholder="#0F766E"
            :data-testid="'hex-' + c.key"
            @update:model-value="set(c.key, typedHex($event).toUpperCase())"
          />
        </div>
      </div>
    </div>

    <div :class="errors?.email_footer_text ? 'has-error' : ''">
      <label for="bf-footer" class="form-label">{{ __('Email footer text') }}</label>
      <textarea id="bf-footer" :value="model.email_footer_text" rows="2" maxlength="300" class="form-input" data-testid="f-footer" @input="set('email_footer_text', ($event.target as HTMLTextAreaElement).value)"></textarea>
      <p class="form-help">{{ __('Added at the bottom of booking emails. Plain text.') }}</p>
      <p v-if="errors?.email_footer_text" class="form-error">{{ errors.email_footer_text }}</p>
    </div>
  </div>
</template>
