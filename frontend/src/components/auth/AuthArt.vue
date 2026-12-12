<script setup lang="ts">
// AuthArt: the picture beside the sign-in form (docs/login-override §4, landing/login.html): the product's 3D
// timetable floor and a quiet "Today" feed. Decoration only: aria-hidden, after the form in reading and tab order,
// shown only from 961 px wide. Every colour is a token, so the tenant's colour (brand.js) recolours it in light and
// dark. Motion is transform and opacity only, and stops under prefers-reduced-motion.
import { __ } from '@/i18n'

const AVATARS = '/assets/benchpress_scheduler/landing/avatars/'
// Where the floor's lit cells sit (px on the 80 px grid) and when each lights up.
const CELLS: [number, number, number][] = [
  [1360, 1600, 0],
  [1680, 1760, 1.4],
  [2080, 1520, 2.8],
  [1520, 1920, 4.2],
  [2320, 1840, 5.6],
  [1200, 1760, 3.5],
  [1920, 2000, 0.7],
  [2480, 1600, 2.1],
  [1760, 1440, 4.9],
  [2160, 2000, 6.3],
]
const FEED = [
  { avatar: 'priya.svg', title: __('Intro call'), who: __('Priya Nair'), when: __('9:30 am') },
  { avatar: 'tom.svg', title: __('Product webinar'), who: __('Tom, 5 seats taken'), when: __('11:00 am') },
  { avatar: 'lena.svg', title: __('Support call'), who: __('Lena, round robin'), when: __('2:30 pm') },
]
</script>

<template>
  <aside class="auth-art" aria-hidden="true" data-testid="auth-art">
    <div class="floor">
      <div class="floor-plane">
        <span
          v-for="([x, y, d], i) in CELLS"
          :key="i"
          class="floor-cell"
          :style="{ left: x + 'px', top: y + 'px', animationDelay: d + 's' }"
        ></span>
      </div>
    </div>
    <div class="art-inner">
      <div class="feed">
        <div class="feed-top">
          <span class="font-semibold text-ink">{{ __('Today') }}</span>
          <span class="text-sm text-ink-2">{{ __('Your bookings') }}</span>
        </div>
        <ol class="feed-list">
          <li v-for="(row, i) in FEED" :key="row.avatar" :style="{ animationDelay: i * 0.9 + 's' }">
            <img :src="AVATARS + row.avatar" alt="" width="36" height="36" class="size-9 rounded-full" />
            <span class="min-w-0">
              <span class="block font-medium text-ink">{{ row.title }}</span>
              <span class="block text-xs text-ink-2">{{ row.who }}</span>
            </span>
            <span class="font-semibold tabular-nums text-accent-text">{{ row.when }}</span>
          </li>
        </ol>
      </div>
      <p class="art-line">{{ __('Your bookings, on your own server.') }}</p>
    </div>
  </aside>
</template>

<style scoped>
.auth-art {
  position: relative;
  overflow: hidden;
  isolation: isolate;
  border-inline-start: var(--rule-hair) solid var(--color-line);
  background: var(--color-sunk);
}
.floor {
  position: absolute;
  left: 50%;
  bottom: 0;
  z-index: -1;
  width: 260%;
  height: 200%;
  transform: translateX(-50%) perspective(900px) rotateX(58deg);
  transform-origin: 50% 100%;
  -webkit-mask-image: linear-gradient(to top, black 0%, black 40%, transparent 100%);
  mask-image: linear-gradient(to top, black 0%, black 40%, transparent 100%);
}
.floor-plane {
  position: absolute;
  inset: -80px 0 0 0;
  --grid: color-mix(in oklab, var(--color-accent-text) 40%, transparent);
  background-image: linear-gradient(var(--grid) 1px, transparent 1px), linear-gradient(90deg, var(--grid) 1px, transparent 1px);
  background-size: 80px 80px;
  animation: floor-move 6s linear infinite;
}
@keyframes floor-move {
  to {
    transform: translateY(80px);
  }
}
.floor-cell {
  position: absolute;
  width: 79px;
  height: 79px;
  margin: 1px 0 0 1px;
  background: color-mix(in oklab, var(--color-accent) 55%, transparent);
  opacity: 0;
  animation: cell-on 7s var(--ease-in-out) infinite;
}
@keyframes cell-on {
  0%,
  100% {
    opacity: 0;
  }
  30%,
  60% {
    opacity: 1;
  }
}
.art-inner {
  position: absolute;
  inset: 0;
  display: grid;
  align-content: center;
  justify-items: center;
  padding: var(--space-2xl);
}
.feed {
  width: min(380px, 100%);
  padding: var(--space-lg);
  border-radius: var(--radius-surface);
  background: var(--color-paper-2);
  border: var(--rule-hair) solid var(--color-line);
}
.feed-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: var(--space-sm);
  padding-bottom: var(--space-sm);
}
.feed-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
}
.feed-list li {
  display: grid;
  grid-template-columns: 36px minmax(0, 1fr) auto;
  gap: var(--space-sm);
  align-items: center;
  padding: var(--space-sm) 0;
  border-top: var(--rule-hair) solid var(--color-line);
  font-size: var(--text-sm);
  opacity: 0;
  animation: feed-in 9s var(--ease-out) infinite;
}
@keyframes feed-in {
  0% {
    opacity: 0;
    transform: translateY(8px);
  }
  8%,
  88% {
    opacity: 1;
    transform: none;
  }
  100% {
    opacity: 0;
  }
}
.art-line {
  margin-top: var(--space-lg);
  max-width: 30ch;
  text-align: center;
  color: var(--color-ink-2);
}
@media (max-width: 960px) {
  .auth-art {
    display: none;
  }
}
@media (prefers-reduced-motion: reduce) {
  .floor-plane,
  .floor-cell,
  .feed-list li {
    animation: none;
  }
  .feed-list li {
    opacity: 1;
  }
  .floor-cell:nth-child(odd) {
    opacity: 0.6;
  }
}
</style>
