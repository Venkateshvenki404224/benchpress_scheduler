<script setup lang="ts">
// UiAvatar: a person's or team's picture, round, with their initials while it loads or when there is none or it fails.
// Reka: https://reka-ui.com/docs/components/avatar
//   parts: Avatar (AvatarRoot, AvatarImage, AvatarFallback)
// APG: none (an image with a text fallback; https://www.w3.org/WAI/tutorials/images/)
// Keyboard: None (not focusable; put it inside a UiButton or UiLink when it opens something).
//
//   <UiAvatar :src="session.image" :name="session.fullName" decorative />      beside the name: hidden from readers
//   <UiAvatar :src="host.photo" :name="host.display_name" size="xl" />          alone: the image is named
//
// Props: src (a URL; '' or null shows the initials), name (initials and the accessible name), size (sm 24 px, md 32 px
//   (default), lg 40 px, xl 64 px), decorative (true: alt="" and the initials are aria-hidden; use it whenever the
//   name is also written next to the avatar). The initials are the first letters of the first and last words; with no
//   name a person icon shows. The picture waits 600 ms before the initials show, so a fast image does not flicker.
// Attributes (data-testid, class) land on the root.
import { computed } from 'vue'
import { AvatarFallback, AvatarImage, AvatarRoot } from 'reka-ui'

defineOptions({ name: 'UiAvatar' })

const props = withDefaults(
  defineProps<{ src?: string | null; name?: string; size?: 'sm' | 'md' | 'lg' | 'xl'; decorative?: boolean }>(),
  { src: undefined, name: '', size: 'md', decorative: false },
)

const initials = computed(() => {
  const words = String(props.name || '').replace(/[^\p{L}\p{N} ]/gu, ' ').split(/\s+/).filter(Boolean)
  if (!words.length) return ''
  return ((words[0][0] || '') + (words.length > 1 ? words[words.length - 1][0] : '')).toUpperCase()
})
const SIZE = { sm: 'size-6 text-xs', md: 'size-8 text-xs', lg: 'size-10 text-sm', xl: 'size-16 text-lg' } as const
const ICON = { sm: 'size-3.5', md: 'size-4', lg: 'size-5', xl: 'size-8' } as const
</script>

<template>
  <AvatarRoot
    class="inline-flex shrink-0 select-none items-center justify-center overflow-hidden rounded-full border border-line bg-sunk align-middle font-semibold text-ink-2"
    :class="SIZE[size]"
    :data-size="size"
  >
    <AvatarImage v-if="src" :src="src" :alt="decorative ? '' : name" class="size-full object-cover" />
    <AvatarFallback :delay-ms="src ? 600 : undefined" class="flex size-full items-center justify-center">
      <span v-if="initials" :aria-hidden="decorative ? 'true' : undefined" :aria-label="decorative ? undefined : name" :role="decorative ? undefined : 'img'">{{ initials }}</span>
      <span v-else class="lucide-user" :class="ICON[size]" aria-hidden="true"></span>
    </AvatarFallback>
  </AvatarRoot>
</template>
