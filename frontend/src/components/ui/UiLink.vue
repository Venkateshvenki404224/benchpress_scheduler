<script setup lang="ts">
// UiLink: a text link, in prose or standing alone (plan 40 D-07 e; 31 2.5.2). A link that looks like a button is
// UiButton with `to` or `href`.
// Reka: https://reka-ui.com/docs/utilities/primitive (Primitive with `as` a or RouterLink, or `asChild`)
// APG: https://www.w3.org/WAI/ARIA/apg/patterns/link/
// Keyboard: Enter follows the link. A disabled link has no href and is not focusable.
//   <UiLink :to="{ name: 'bookings' }">{{ __('All bookings') }}</UiLink>
//   <UiLink href="https://support.google.com/..." external>{{ __('Google help') }}</UiLink>   new tab, says so
//   <UiLink :to="row.to" standalone tone="accent" :aria-label="__('Open {0}', [row.title])">{{ __('Open') }}</UiLink>
// tone: accent (tenant link colour, default) | ink (same colour as the text around it) | muted (secondary text).
// standalone: a link on its own line or in a row gets a 24 px tall target (WCAG 2.2 2.5.8); links inside a sentence
//   need none. Always underlined, so a link never relies on colour alone (WCAG 1.4.1).
// plain: no underline, for links that are not in running text and are marked by their place and an icon, such as the
//   app's navigation list (T-25). Never use it for a link inside a sentence.
// Attributes (data-testid, aria-*, class) land on the <a>.
import { computed } from 'vue'
import type { Component } from 'vue'
import { Primitive, type AsTag } from 'reka-ui'
import { RouterLink, type RouteLocationRaw } from 'vue-router'
import { __ } from '@/i18n'

defineOptions({ name: 'UiLink' })

const props = withDefaults(
  defineProps<{
    to?: RouteLocationRaw
    href?: string
    /** Opens in a new tab with rel="noopener noreferrer" and tells screen readers so. */
    external?: boolean
    tone?: 'accent' | 'ink' | 'muted'
    standalone?: boolean
    /** No underline: navigation lists only (see the header). */
    plain?: boolean
    disabled?: boolean
    as?: AsTag | Component
    asChild?: boolean
  }>(),
  { to: undefined, href: undefined, tone: 'accent', as: undefined, asChild: false },
)

const tag = computed<AsTag | Component>(() => props.as || (props.to && !props.disabled ? RouterLink : 'a'))
const bind = computed(() => {
  if (props.asChild) return {}
  if (props.disabled) return { 'aria-disabled': 'true' }
  const out: Record<string, unknown> = props.to ? { to: props.to } : { href: props.href }
  if (props.external) Object.assign(out, { target: '_blank', rel: 'noopener noreferrer' })
  return out
})

const TONE = { accent: 'text-accent-text', ink: 'text-inherit', muted: 'text-ink-2' } as const
const cls = computed(() => [
  props.plain ? 'no-underline' : 'underline decoration-1 underline-offset-2 hover:decoration-2',
  'transition-colors duration-micro',
  'aria-disabled:cursor-not-allowed aria-disabled:no-underline aria-disabled:opacity-60',
  TONE[props.tone],
  props.standalone ? 'inline-flex min-h-6 items-center [@media(pointer:coarse)]:min-h-11' : '',
])
</script>

<template>
  <Primitive :as="asChild ? undefined : tag" :as-child="asChild" v-bind="bind" :class="cls">
    <slot />
    <span v-if="external && !asChild" class="visually-hidden">&nbsp;{{ __('(opens in a new tab)') }}</span>
  </Primitive>
</template>
