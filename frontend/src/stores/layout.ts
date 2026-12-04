// Shell layout state (R-05, design/reskin/layout.md §2): sidebar open / rail / drawer, by viewport width.
//   >= 1536 px  open (260 px) by default        1024-1535 px  rail (70 px) by default     < 1024 px  drawer
// The user's open/rail choice is remembered per browser (localStorage `sched-sidebar`, try/catch); it never changes the
// drawer behaviour on phones.
import { computed, reactive } from 'vue'

const KEY = 'sched-sidebar'
function stored(): 'open' | 'rail' | null {
  try {
    const v = window.localStorage.getItem(KEY)
    return v === 'open' || v === 'rail' ? v : null
  } catch {
    return null
  }
}

const mqLg = window.matchMedia('(min-width: 1024px)')
const mqWide = window.matchMedia('(min-width: 1536px)')

export const layout = reactive({
  lg: mqLg.matches,
  wide: mqWide.matches,
  pref: stored(),
  drawerOpen: false,
})

const onChange = () => {
  layout.lg = mqLg.matches
  layout.wide = mqWide.matches
  if (layout.lg) layout.drawerOpen = false
}
mqLg.addEventListener?.('change', onChange)
mqWide.addEventListener?.('change', onChange)

/** open | rail | drawer | drawer-open (the `data-sidebar` attribute care.css styles). */
export const sidebarState = computed(() => {
  if (!layout.lg) return layout.drawerOpen ? 'drawer-open' : 'drawer'
  return layout.pref || (layout.wide ? 'open' : 'rail')
})

function remember(v: 'open' | 'rail') {
  layout.pref = v
  try {
    window.localStorage.setItem(KEY, v)
  } catch {
    // storage blocked: the choice lasts for this page only
  }
}

/** Header ≡: open <-> rail at lg+, opens the drawer below lg. */
export function toggleSidebar() {
  if (!layout.lg) layout.drawerOpen = !layout.drawerOpen
  else remember(sidebarState.value === 'open' ? 'rail' : 'open')
}
/** Sidebar head « / ×: rail at lg+, closes the drawer below lg. */
export function collapseSidebar() {
  if (!layout.lg) layout.drawerOpen = false
  else remember('rail')
}
export function closeDrawer() {
  layout.drawerOpen = false
}
