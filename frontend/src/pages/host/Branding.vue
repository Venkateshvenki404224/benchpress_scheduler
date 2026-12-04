<script setup lang="ts">
// Branding (admin, plan 4.1 T-36): "Make it yours". One record drives the host app and every booking page. The form
// has a live preview of the header and a booking card (light and dark) that follows every edit before Save.
import { computed, onMounted, ref, watch } from 'vue'
import PageHeader from '@/components/common/PageHeader.vue'
import StateMessage from '@/components/common/StateMessage.vue'
import BrandForm, { isHex, type BrandData } from '@/components/host/BrandForm.vue'
import { UiButton, UiPanel, UiTabs } from '@/components/ui'
import { __ } from '@/i18n'
import { api, ApiError } from '@/api'
import { brandPalette, initialsOf, triplet } from '@/design/brand.js'
import { errorMessage } from '@/lib/errors'
import { toast } from '@/lib/toast'
import { effectiveAccent, updateBranding } from '@/stores/branding'

const DEFAULTS: BrandData = {
  organisation_name: '',
  short_name: '',
  logo: '',
  logo_dark: '',
  favicon: '',
  primary_color: '#4361EE',
  accent_color: '',
  email_footer_text: '',
}

const loading = ref(true)
const loadError = ref<unknown>(null)
const form = ref<BrandData>({ ...DEFAULTS })
// What the server last gave us: an unchanged image (for example the built-in demo logo) is not sent back, because
// the server only accepts files uploaded through the uploader.
let loaded: Partial<BrandData> = {}
const errors = ref<Partial<Record<keyof BrandData, string>>>({})
const saving = ref(false)
const mode = ref<'light' | 'dark'>('light')

/** The record as the API sends it (field names of the Scheduler Branding doctype; older sample keys tolerated). */
function normalise(r: Record<string, any> | null | undefined): BrandData {
  const s = (v: unknown) => (typeof v === 'string' ? v : '')
  const x = r || {}
  return {
    organisation_name: s(x.organisation_name) || s(x.brand_name),
    short_name: s(x.short_name),
    logo: s(x.logo),
    logo_dark: s(x.logo_dark),
    favicon: s(x.favicon),
    primary_color: (s(x.primary_color) || DEFAULTS.primary_color).toUpperCase(),
    accent_color: s(x.accent_color).toUpperCase() || DEFAULTS.accent_color,
    email_footer_text: s(x.email_footer_text) || s(x.footer_text),
  }
}

async function load() {
  loading.value = true
  loadError.value = null
  try {
    form.value = normalise(await api.get('admin.get_branding'))
    loaded = { ...form.value }
  } catch (e) {
    loadError.value = e
  } finally {
    loading.value = false
  }
}
onMounted(load)
// An edit clears the old field errors (the hex field keeps its own live check).
watch(form, () => (errors.value = {}))

function validate(): boolean {
  const e: Partial<Record<keyof BrandData, string>> = {}
  if (!form.value.organisation_name.trim()) e.organisation_name = __('Enter the organisation name.')
  if (!isHex(form.value.primary_color)) e.primary_color = __('Enter a colour as #RRGGBB, for example #0F766E.')
  if (form.value.accent_color && !isHex(form.value.accent_color)) e.accent_color = __('Enter a colour as #RRGGBB, for example #0F766E.')
  errors.value = e
  return Object.keys(e).length === 0
}

async function save() {
  if (!validate()) {
    toast.error(__('Not saved. Fix the highlighted fields.'))
    return
  }
  saving.value = true
  try {
    const payload = { ...form.value, organisation_name: form.value.organisation_name.trim(), short_name: form.value.short_name.trim() }
    const send: Record<string, unknown> = { ...payload }
    for (const k of ['logo', 'logo_dark', 'favicon'] as const) if (payload[k] === loaded[k]) delete send[k]
    const saved = await api.post('admin.save_branding', { branding: send })
    const next = normalise({ ...payload, ...(saved && typeof saved === 'object' && saved.organisation_name ? saved : {}) })
    form.value = next
    loaded = { ...next }
    updateBranding(next)
    toast.success(__('Branding saved'))
  } catch (e: any) {
    const fields = e instanceof ApiError ? e.data?.fields : null
    if (fields && typeof fields === 'object') errors.value = Object.fromEntries(Object.entries(fields).map(([k, v]) => [k, String(v)]))
    toast.error(__('Not saved. {0}', [errorMessage(e)]))
  } finally {
    saving.value = false
  }
}

const modeTabs = computed(() => [
  { value: 'light', label: __('Light') },
  { value: 'dark', label: __('Dark') },
])

// Preview: the same derived palette the real app uses (design/brand.js), written as CSS variables on the preview box
// only, so the host app's own colours stay put until Save.
const previewStyle = computed(() => {
  const m = mode.value
  const p = brandPalette(isHex(form.value.primary_color) ? form.value.primary_color : DEFAULTS.primary_color, m)
  const a = brandPalette(effectiveAccent(form.value), m)
  return {
    '--bc-brand': triplet(p.fill),
    '--bc-brand-fg': triplet(p.fg),
    '--bc-brand-text': triplet(p.text),
    '--bc-brand-light': triplet(p.light),
    '--bc-brand-strong': triplet(p.strong),
    '--bc-ring': triplet(p.ring),
    '--bc-accent': triplet(a.fill),
    '--bc-accent-fg': triplet(a.fg),
    '--bc-accent-text': triplet(a.text),
  } as Record<string, string>
})
const previewName = computed(() => form.value.short_name.trim() || form.value.organisation_name.trim() || __('Your organisation'))
const previewLogo = computed(() => (mode.value === 'dark' && form.value.logo_dark) || form.value.logo)
const previewMark = computed(() => form.value.favicon)
const previewWeek = ['M', 'T', 'W', 'T', 'F', 'S', 'S']
// Two weeks of a mini month: the first Saturday and Sunday and the last two days have no times.
const previewDays = Array.from({ length: 14 }, (_, i) => i + 1)
const previewTimes = ['09:00', '09:30', '10:30']
</script>

<template>
  <div data-testid="page-branding">
    <PageHeader :title="__('Branding')" :subtitle="__('Make it yours')">
      <template #actions>
        <UiButton variant="primary" :label="__('Save')" :loading="saving" :disabled="loading || !!loadError" data-testid="save-branding" @click="save" />
      </template>
    </PageHeader>
    <StateMessage v-if="loading" state="loading" :rows="6" />
    <StateMessage v-else-if="loadError" state="error" :error="loadError" @retry="load" />
    <div v-else class="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
      <UiPanel :title="__('Your brand')">
        <BrandForm v-model="form" :errors="errors" />
      </UiPanel>

      <UiPanel :title="__('Preview')" data-testid="brand-preview-panel">
        <div class="mb-3 max-w-48">
          <UiTabs v-model="mode" :tabs="modeTabs" variant="segmented" :ariaLabel="__('Preview mode')" data-testid="preview-mode" />
        </div>
        <div :class="mode === 'dark' ? 'dark' : ''" :style="previewStyle" data-testid="brand-preview" :data-mode="mode">
          <div class="overflow-hidden rounded-lg border border-line bg-canvas">
            <!-- header -->
            <div class="flex items-center gap-2.5 border-b border-line bg-surface px-4 py-3" data-testid="preview-header">
              <img v-if="previewLogo" :src="previewLogo" alt="" class="max-h-8 max-w-40 object-contain" data-testid="preview-logo" />
              <template v-else>
                <img v-if="previewMark" :src="previewMark" alt="" class="size-8 rounded-md object-contain" />
                <span v-else class="flex size-8 items-center justify-center rounded-md bg-primary text-xs font-bold text-primary-fg" aria-hidden="true">{{ initialsOf(previewName) }}</span>
                <span class="truncate text-sm font-bold text-ink" data-testid="preview-name">{{ previewName }}</span>
              </template>
            </div>
            <!-- booking card -->
            <div class="p-4">
              <div class="rounded-lg border border-line bg-surface p-4 shadow-sm" data-testid="preview-card">
                <div class="flex items-center gap-2.5">
                  <span class="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-fg" aria-hidden="true">{{ initialsOf(previewName) }}</span>
                  <div class="min-w-0">
                    <p class="truncate text-xs font-semibold text-ink-faint">{{ previewName }}</p>
                    <p class="truncate text-sm font-bold text-ink">{{ __('Intro call') }} · {{ __('30 min') }}</p>
                  </div>
                </div>
                <div class="mt-3 grid grid-cols-7 gap-1 text-center text-[11px] leading-none">
                  <span v-for="(w, i) in previewWeek" :key="'w' + i" class="pb-1 font-bold uppercase text-ink-faint">{{ w }}</span>
                  <span
                    v-for="d in previewDays"
                    :key="d"
                    class="flex aspect-square items-center justify-center rounded-md font-semibold"
                    :class="d === 9 ? 'bg-primary text-primary-fg' : d % 7 === 6 || d % 7 === 0 ? 'text-ink-faint' : 'bg-primary-light text-primary-strong'"
                    >{{ d }}</span
                  >
                </div>
                <div class="mt-3 flex flex-wrap gap-1.5">
                  <span
                    v-for="(t, i) in previewTimes"
                    :key="t"
                    class="rounded-md border px-2.5 py-1 text-center text-xs font-semibold tabular-nums"
                    :class="i === 1 ? 'border-primary bg-primary text-primary-fg' : 'border-line text-ink'"
                    >{{ t }}</span
                  >
                </div>
                <div class="mt-3 flex items-center justify-between gap-2">
                  <span class="rounded-full px-2 py-0.5 text-xs font-semibold" style="background: rgb(var(--bc-accent)); color: rgb(var(--bc-accent-fg))">{{ __('Accent') }}</span>
                  <span class="btn btn-primary btn-sm pointer-events-none">{{ __('Confirm') }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
        <p class="form-help mt-2">{{ __('The preview updates as you type. Save to apply it to the app and every booking page.') }}</p>
      </UiPanel>
    </div>
  </div>
</template>
