<script lang="ts">
import { paletteSwatches } from '@/components/ui/UiColorField.vue'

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

/** The branding swatches, in the order of design/swatches.json (the one list; UiColorField draws them). */
export const SWATCHES: string[] = paletteSwatches('branding').map((s) => s.value)
const HEX = /^#[0-9A-Fa-f]{6}$/

/** True for exactly #RRGGBB (six hex digits, leading #). */
export function isHex(v: string): boolean {
  return HEX.test(String(v || '').trim())
}
/** Takes the hex digits as typed, with or without the leading #; returns '#' + the digits so far (at most six). */
export function typedHex(v: string): string {
  const d = String(v || '').replace(/[^0-9a-fA-F]/g, '').slice(0, 6)
  return '#' + d
}

/**
 * The custom properties of one mode as the page's stylesheets define them (tokens.css `:root` or `.dark`), without
 * the accent group (that comes from brandVars). Set inline on an element, they give it that mode's ground and ink
 * whatever mode the app is in: the Branding preview and the light-logo tile use them. Read once per mode; empty where
 * the stylesheets cannot be read (tests).
 */
const modeCache: Partial<Record<'light' | 'dark', Record<string, string>>> = {}
export function modeTokens(m: 'light' | 'dark'): Record<string, string> {
  if (modeCache[m]) return modeCache[m]!
  const selector = m === 'dark' ? '.dark' : ':root'
  const out: Record<string, string> = {}
  const walk = (rules: CSSRuleList) => {
    for (const r of Array.from(rules)) {
      const style = (r as CSSStyleRule).style
      const sel = (r as CSSStyleRule).selectorText
      if (sel && style && sel.split(',').some((s) => s.trim() === selector)) {
        for (let i = 0; i < style.length; i++) {
          const p = style[i]
          if (p.startsWith('--') && !p.startsWith('--color-accent')) out[p] = style.getPropertyValue(p).trim()
        }
      } else if ((r as CSSGroupingRule).cssRules) walk((r as CSSGroupingRule).cssRules)
    }
  }
  if (typeof document !== 'undefined') {
    for (const sheet of Array.from(document.styleSheets)) {
      try {
        walk(sheet.cssRules)
      } catch {
        // a stylesheet from another origin cannot be read; the app has none
      }
    }
  }
  return (modeCache[m] = out)
}
</script>

<script setup lang="ts">
// Branding fields (44-ux-spec.md section 6.12, T-45). Three groups: the organisation's names, the brand (logo, dark
// logo, favicon, one brand colour) and the email footer. Every control is a kit component: UiInput, UiFileField
// (Frappe's standard upload_file, public files), UiColorField (swatches from design/swatches.json and a #RRGGBB
// field, never a native colour input), UiTextarea. The page (Branding.vue) wraps it in UiForm and saves.
//
// One colour field. The stored accent_color drives no token of the new design system (brand.js builds every tenant
// token from primary_color), so the page does not show it and never changes it (section 6.12; build-messages T-05).
// No toast here: a chosen image shows in its slot with "Not saved yet. Save to keep it."; a refused or failed upload
// shows under its button (section 10, rows 3 and 16).
import { computed, ref } from 'vue'
import { UiColorField, UiFileField, UiButton, UiInput, UiTextarea } from '@/components/ui'
import { __ } from '@/i18n'
import { DEFAULT_BRANDING } from '@/design/brand.js'

const model = defineModel<BrandData>({ required: true })
const props = defineProps<{
  errors?: Partial<Record<keyof BrandData, string>>
  /** The record as last loaded or saved: an image that differs from it is "Not saved yet". */
  saved?: Partial<BrandData>
}>()

function set<K extends keyof BrandData>(k: K, v: BrandData[K]) {
  model.value = { ...model.value, [k]: v }
}

type SlotKey = 'logo' | 'logo_dark' | 'favicon'
const slots: { key: SlotKey; label: () => string; help: () => string; icon: string }[] = [
  { key: 'logo', label: () => __('Logo'), help: () => __('Shown in the header and on booking pages.'), icon: 'lucide-image' },
  { key: 'logo_dark', label: () => __('Dark logo'), help: () => __('Used on dark backgrounds. Optional.'), icon: 'lucide-moon' },
  { key: 'favicon', label: () => __('Favicon'), help: () => __('A small square image for the browser tab.'), icon: 'lucide-app-window' },
]
/** The logo tile takes the light tokens inline (there is no light class to put inside .dark); the dark-logo tile has .dark. */
function plateStyle(key: SlotKey): Record<string, string> | undefined {
  if (key === 'logo') return { ...modeTokens('light'), colorScheme: 'light' }
  if (key === 'logo_dark') return { colorScheme: 'dark' }
  return undefined
}
const uploading = ref<SlotKey | null>(null)
const uploadError = ref<Partial<Record<SlotKey, string>>>({})

async function upload(key: SlotKey, f: File) {
  uploading.value = key
  uploadError.value = { ...uploadError.value, [key]: '' }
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
    set(key, url)
  } catch {
    uploadError.value = { ...uploadError.value, [key]: __('Could not upload the image. Try again.') }
  } finally {
    uploading.value = null
  }
}
function remove(key: SlotKey) {
  uploadError.value = { ...uploadError.value, [key]: '' }
  set(key, '')
}
const pending = (key: SlotKey) => !!model.value[key] && model.value[key] !== (props.saved?.[key] ?? '')

// A record that arrives with a colour that is not #RRGGBB shows the message at once; after the first edit the
// field checks itself (when it is left, or when the form is saved).
const startBad = ref(!isHex(model.value.primary_color))
const colourError = computed(() => {
  if (props.errors?.primary_color) return props.errors.primary_color
  if (startBad.value && !isHex(model.value.primary_color)) return __('Enter a colour as #RRGGBB, for example {0}.', [DEFAULT_BRANDING.primary_color])
  return undefined
})
function setColour(v: string) {
  startBad.value = false
  set('primary_color', v)
}

const nameCheck = (v: unknown) => (String(v ?? '').trim() ? undefined : __('Enter the organisation name.'))
</script>

<template>
  <div class="flex flex-col gap-10" data-testid="brand-form">
    <section class="flex flex-col gap-5" aria-labelledby="bf-org">
      <h2 id="bf-org" class="text-md font-semibold text-ink">{{ __('Your organisation') }}</h2>
      <UiInput
        :model-value="model.organisation_name"
        name="organisation_name"
        :label="__('Organisation name')"
        :help="__('Shown in the header, on booking pages and in emails.')"
        :error="errors?.organisation_name"
        required
        :required-message="__('Enter the organisation name.')"
        :validate="nameCheck"
        maxlength="80"
        autocomplete="organization"
        data-testid="f-org-name"
        @update:model-value="set('organisation_name', $event)"
      />
      <UiInput
        class="max-w-64"
        :model-value="model.short_name"
        name="short_name"
        :label="__('Short name')"
        :help="__('Optional. Used in the sidebar and the browser tab.')"
        :error="errors?.short_name"
        maxlength="24"
        data-testid="f-short-name"
        @update:model-value="set('short_name', $event)"
      />
    </section>

    <section class="flex flex-col gap-5" aria-labelledby="bf-brand">
      <h2 id="bf-brand" class="text-md font-semibold text-ink">{{ __('Your brand') }}</h2>
      <ul class="flex flex-col gap-5" role="list">
        <li v-for="s in slots" :key="s.key" class="flex items-start gap-4" :data-testid="'slot-' + s.key">
          <!-- Each logo sits on the ground it is made for, in either app mode (CEO-R M12): the logo on a light plate,
               the dark logo on a dark plate, so the admin sees each as invitees will. The favicon follows the app. -->
          <div
            class="flex h-16 w-28 shrink-0 items-center justify-center rounded-control border border-line bg-sunk p-2"
            :class="s.key === 'logo_dark' ? 'dark' : ''"
            :style="plateStyle(s.key)"
            :data-plate="s.key === 'logo' ? 'light' : s.key === 'logo_dark' ? 'dark' : undefined"
          >
            <img v-if="model[s.key]" :src="model[s.key]" :alt="s.label()" class="max-h-12 max-w-full object-contain" :data-testid="'img-' + s.key" />
            <span v-else class="size-6 text-ink-2" :class="s.icon" aria-hidden="true"></span>
          </div>
          <div class="flex min-w-0 flex-1 flex-col gap-1">
            <p class="text-sm font-medium text-ink">{{ s.label() }}</p>
            <p class="text-sm text-ink-2">{{ s.help() }}</p>
            <UiFileField
              class="mt-1"
              size="sm"
              :label="model[s.key] ? __('Replace') : __('Upload')"
              :file-label="__('{0} file', [s.label()])"
              :aria-label="__('{0}: {1}', [model[s.key] ? __('Replace') : __('Upload'), s.label()])"
              :loading="uploading === s.key"
              :loading-text="__('Uploading')"
              :error="uploadError[s.key] || errors?.[s.key]"
              :data-testid="'choose-' + s.key"
              :input-testid="'file-' + s.key"
              @select="(file: File) => upload(s.key, file)"
            >
              <UiButton
                v-if="model[s.key]"
                size="sm"
                variant="quiet"
                :label="__('Remove')"
                :aria-label="__('{0}: {1}', [__('Remove'), s.label()])"
                :data-testid="'remove-' + s.key"
                @click="remove(s.key)"
              />
            </UiFileField>
            <p v-if="pending(s.key)" class="text-sm text-ink-2" :data-testid="'pending-' + s.key">{{ __('Not saved yet. Save to keep it.') }}</p>
          </div>
        </li>
      </ul>
      <UiColorField
        :model-value="model.primary_color"
        palette="branding"
        field="primary_color"
        name="primary_color"
        :label="__('Brand colour')"
        :help="__('Buttons, the selected day and time, and links. We adjust its shade so text stays readable in light and dark mode.')"
        :error="colourError"
        required
        @update:model-value="setColour"
      />
    </section>

    <section class="flex flex-col gap-5" aria-labelledby="bf-email">
      <h2 id="bf-email" class="text-md font-semibold text-ink">{{ __('Emails') }}</h2>
      <UiTextarea
        :model-value="model.email_footer_text"
        name="email_footer_text"
        :label="__('Email footer text')"
        :help="__('Added at the bottom of booking emails. Plain text.')"
        :error="errors?.email_footer_text"
        :rows="2"
        maxlength="300"
        data-testid="f-footer"
        @update:model-value="set('email_footer_text', $event)"
      />
    </section>
  </div>
</template>
