// Host app routes (plan 40 §4.1), mounted under /scheduler. Every route is lazy. `meta.section` marks the sidebar entry,
// `meta.title` is the page name (translated where defined), `meta.admin` routes are for workspace admins: anyone else
// is sent to /forbidden (the server refuses the data anyway).
//
// fe2 replaces the four imports marked "fe2" with its own pages (T-35, T-36); that is additive and logged.
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { isAdmin, isSystemManager, session } from '@/stores/session'
import { pageTitleFor } from '@/stores/branding'
import { __ } from '@/i18n'
import { SETTINGS_SECTIONS, settingsSection, type SettingsSection } from '@/lib/settings'

// Settings (owner, 11 Dec 2026): Profile, Workspace, Branding, People, Integrations and the Activity log open in the
// Settings dialog (`?settings=<key>`, components/shell/SettingsDialog.vue) over the screen behind. Their old
// addresses redirect to the dialog over the Dashboard, keeping any query (the Activity log's status filter, the
// provider sign-in's oauth/gmail flags). An admin-only section is /forbidden for anyone else (checked below).
const settingsRedirect = (s: SettingsSection): RouteRecordRaw => ({
  path: s.path,
  redirect: (to) => ({ path: '/', query: { ...to.query, settings: s.key } }),
})

declare module 'vue-router' {
  interface RouteMeta {
    section?: string
    title?: string
    admin?: boolean
    bare?: boolean
  }
}

export const router = createRouter({
  history: createWebHistory('/scheduler/'),
  routes: [
    { path: '/', component: () => import('./pages/host/Dashboard.vue'), meta: { section: 'dashboard', title: __('Dashboard') } },
    { path: '/event-types', component: () => import('./pages/host/EventTypes.vue'), meta: { section: 'event-types', title: __('Event types') } },
    { path: '/event-types/new', component: () => import('./pages/host/EventTypeEditor.vue'), meta: { section: 'event-types', title: __('New event type') } },
    { path: '/event-types/:name', component: () => import('./pages/host/EventTypeEditor.vue'), meta: { section: 'event-types', title: __('Event type') } },
    { path: '/availability', component: () => import('./pages/host/Availability.vue'), meta: { section: 'availability', title: __('Availability') } },
    {
      path: '/bookings',
      component: () => import('./pages/host/Bookings.vue'),
      meta: { section: 'bookings', title: __('Bookings') },
      // The detail drawer is the child route; the list stays mounted behind it.
      children: [{ path: ':uid', component: () => import('./components/host/BookingDrawer.vue'), meta: { section: 'bookings', title: __('Booking') } }],
    },
    { path: '/reports', component: () => import('./pages/host/Reports.vue'), meta: { section: 'reports', title: __('Reports') } },
    { path: '/teams', component: () => import('./pages/host/Teams.vue'), meta: { section: 'teams', title: __('Teams') } },
    { path: '/teams/:name', component: () => import('./pages/host/TeamDetail.vue'), meta: { section: 'teams', title: __('Team') } },
    ...SETTINGS_SECTIONS.map(settingsRedirect),
    { path: '/forbidden', component: () => import('./components/common/ForbiddenPage.vue'), meta: { title: __('Not allowed') } },
    { path: '/:pathMatch(.*)*', component: () => import('./components/common/NotFoundPage.vue'), meta: { title: __('Page not found') } },
  ],
  scrollBehavior: (to, from, saved) => saved || (to.path === from.path ? undefined : { top: 0 }),
})

router.beforeEach((to) => {
  if (to.meta.admin && !isAdmin()) return { path: '/forbidden', replace: true }
  // Availability is for people who take bookings: an admin without a host profile goes to the dashboard instead.
  if (to.path === '/availability' && !session.host) return { path: '/', replace: true }
  if (to.query.settings !== undefined) {
    const s = settingsSection(to.query.settings)
    if (s?.admin && !isAdmin()) return { path: '/forbidden', replace: true }
    if (s?.staff && !isSystemManager()) return { path: '/forbidden', replace: true }
    // An unknown section opens Profile.
    if (!s) return { path: to.path, query: { ...to.query, settings: 'profile' }, replace: true }
  }
  return true
})

router.afterEach((to) => {
  const s = settingsSection(to.query.settings)
  document.title = pageTitleFor(s ? s.label : to.meta.title || '')
})
