// Shell layout state (44-ux-spec.md section 2.1): a sidebar with labels from 1024 px, and below that a navigation
// drawer (UiDrawer). There is no icon rail and nothing animates a width (plan 40 D-21).
import { reactive } from 'vue'

/** The width from which the sidebar is shown (Tailwind `lg`). */
export const SIDEBAR_FROM = 1024

const mqLg = window.matchMedia(`(min-width: ${SIDEBAR_FROM}px)`)

export const layout = reactive({
  /** 1024 px and wider: the sidebar is shown and the drawer is not used. */
  lg: mqLg.matches,
  /** The navigation drawer is open (below 1024 px only). */
  navOpen: false,
})

mqLg.addEventListener?.('change', () => {
  layout.lg = mqLg.matches
  if (layout.lg) layout.navOpen = false
})

/** Header menu button (below 1024 px). */
export function openNav() {
  if (!layout.lg) layout.navOpen = true
}
export function closeNav() {
  layout.navOpen = false
}
