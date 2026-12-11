<script lang="ts">
// UiButton: every button and every link that looks like a button (plan 40 D-03, 31 2.5.1).
// Reka: https://reka-ui.com/docs/utilities/primitive (Primitive with `as` / `asChild`: button, a or RouterLink)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/button/ ; with `to` or `href` it is a link:
//   https://www.w3.org/WAI/ARIA/apg/patterns/link/
// Keyboard: Enter and Space press a button; Enter follows a link. Disabled and loading buttons are skipped by Tab
//   (native disabled); a disabled link has no href and is not focusable.
//   <UiButton variant="primary" :label="__('Save')" :loading="saving" kbd="Ctrl+S" @click="save" />
//   <UiButton :to="{ name: 'event-types' }" :label="__('Event types')" />      renders a RouterLink (<a>)
//   <UiButton href="/book/demo-host1" variant="quiet" :label="__('Open booking page')" />
//   <UiButton icon="lucide-x" :aria-label="__('Close')" variant="quiet" />    icon only: square, needs aria-label
// variant: primary (tenant colour fill, one per view) | secondary (default) | quiet (text in the tenant colour) |
//   danger (danger text and an edge; it confirms through UiAlertDialog). Legacy names still work and print a dev
//   warning: solid, success -> primary; outline, subtle, outline-primary -> secondary; outline-danger -> danger;
//   ghost, link -> quiet. qa's check script counts them; the gate target is 0.
// size: sm 32 px | md 36 px (host default) | lg 40 px | touch 44 px with 16 px text (guest default). Under a coarse
//   pointer every size grows to 44 px. Text never wraps (white-space: nowrap).
// Attributes (data-testid, aria-*, class, @click) land on the focusable element, also with asChild.
export type UiButtonVariant = 'primary' | 'secondary' | 'quiet' | 'danger'

export const LEGACY_VARIANTS: Record<string, UiButtonVariant> = {
  solid: 'primary',
  success: 'primary',
  outline: 'secondary',
  subtle: 'secondary',
  'outline-primary': 'secondary',
  'outline-danger': 'danger',
  ghost: 'quiet',
  link: 'quiet',
}

const warned = new Set<string>()
function warnLegacy(name: string, to: UiButtonVariant) {
  if (!import.meta.env.DEV || warned.has(name)) return
  warned.add(name)
  console.warn(`[UiButton] variant "${name}" is a legacy name; use "${to}".`)
}

/** The new variant for any name (legacy names mapped, unknown names fall back to secondary). */
export function buttonVariant(name: string | undefined): UiButtonVariant {
  if (!name) return 'secondary'
  if (name === 'primary' || name === 'secondary' || name === 'quiet' || name === 'danger') return name
  const mapped = LEGACY_VARIANTS[name] || 'secondary'
  warnLegacy(name, mapped)
  return mapped
}
</script>

<script setup lang="ts">
import { computed, useSlots } from 'vue'
import { Primitive, type AsTag } from 'reka-ui'
import { RouterLink, type RouteLocationRaw } from 'vue-router'
import type { Component } from 'vue'
import { boot } from '@/boot'
import type { UiSize } from './types'

defineOptions({ name: 'UiButton' })

const props = withDefaults(
  defineProps<{
    label?: string
    variant?: string
    size?: UiSize
    loading?: boolean
    loadingText?: string
    disabled?: boolean
    icon?: string
    iconRight?: string
    kbd?: string
    type?: 'button' | 'submit' | 'reset'
    /** Router location: renders a RouterLink. */
    to?: RouteLocationRaw
    /** URL: renders an <a>. */
    href?: string
    as?: AsTag | Component
    asChild?: boolean
  }>(),
  {
    label: undefined,
    variant: 'secondary',
    size: undefined,
    loadingText: undefined,
    icon: undefined,
    iconRight: undefined,
    kbd: undefined,
    type: 'button',
    to: undefined,
    href: undefined,
    as: undefined,
    asChild: false,
  },
)

const slots = useSlots()
const v = computed(() => buttonVariant(props.variant))
const size = computed<UiSize>(() => props.size || (boot.kind === 'guest' ? 'touch' : 'md'))
const inert = computed(() => props.disabled || props.loading)
const isLink = computed(() => !!props.to || !!props.href)

const tag = computed<AsTag | Component>(() => {
  if (props.as) return props.as
  if (isLink.value) return props.disabled ? 'a' : props.to ? RouterLink : 'a'
  return 'button'
})
const isButton = computed(() => !props.asChild && tag.value === 'button')

const bind = computed(() => {
  if (props.asChild) return {}
  if (isButton.value) return { type: props.type, disabled: inert.value || undefined }
  if (isLink.value && props.disabled) return { 'aria-disabled': 'true' } // no href: not focusable, not followed
  if (props.to) return { to: props.to }
  if (props.href) return { href: props.href }
  return {}
})

const text = computed(() => (props.loading && props.loadingText ? props.loadingText : props.label))
const iconOnly = computed(() => !text.value && !slots.default && !!(props.icon || props.loading))

const VARIANT: Record<UiButtonVariant, string> = {
  primary: 'border-transparent bg-accent text-accent-ink hover:brightness-95',
  secondary: 'border-edge bg-paper-2 text-ink hover:bg-sunk',
  quiet: 'border-transparent bg-transparent text-accent-text hover:bg-accent-soft',
  danger: 'border-edge bg-paper-2 text-danger hover:bg-danger-soft',
}
const SIZE: Record<UiSize, string> = {
  sm: 'min-h-8 px-3 text-sm',
  md: 'min-h-9 px-3.5 text-sm',
  lg: 'min-h-10 px-4 text-sm',
  touch: 'min-h-11 px-4 text-md',
}
const SQUARE: Record<UiSize, string> = { sm: 'min-w-8 px-0', md: 'min-w-9 px-0', lg: 'min-w-10 px-0', touch: 'min-w-11 px-0' }

// The fixed classes are in the template (so the design linter sees the hover, active and disabled states).
const cls = computed(() => [
  VARIANT[v.value],
  SIZE[size.value],
  iconOnly.value ? `${SQUARE[size.value]} [@media(pointer:coarse)]:min-w-11` : '',
])
</script>

<template>
  <Primitive
    :as="asChild ? undefined : tag"
    :as-child="asChild"
    v-bind="bind"
    class="inline-flex shrink-0 select-none items-center justify-center gap-2 whitespace-nowrap rounded-control border font-medium no-underline transition duration-micro active:brightness-90 disabled:cursor-not-allowed disabled:opacity-60 aria-disabled:cursor-not-allowed aria-disabled:opacity-60 [@media(pointer:coarse)]:min-h-11"
    :class="cls"
    :aria-busy="loading || undefined"
    :data-variant="v"
  >
    <slot v-if="asChild" />
    <template v-else>
      <span v-if="loading" class="lucide-loader-circle size-4 shrink-0 motion-safe:animate-spin" aria-hidden="true"></span>
      <span v-else-if="icon" class="size-4 shrink-0" :class="icon" aria-hidden="true"></span>
      <slot>{{ text }}</slot>
      <span v-if="iconRight" class="size-4 shrink-0" :class="iconRight" aria-hidden="true"></span>
      <kbd v-if="kbd" class="ms-1 text-xs font-normal text-ink-2">{{ kbd }}</kbd>
    </template>
  </Primitive>
</template>
