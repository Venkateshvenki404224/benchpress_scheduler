// Host app routes (plan 40 §4.1), mounted under /scheduler. Every route is lazy. `meta.section` marks the sidebar entry,
// `meta.title` is the page name (translated where shown), `meta.admin` routes are for workspace admins: anyone else
// is sent to /forbidden (the server refuses the data anyway).
//
// fe2 replaces the four imports marked "fe2" with its own pages (T-35, T-36); that is additive and logged.
import { createRouter, createWebHistory } from 'vue-router'
import { isAdmin } from '@/stores/session'
import { pageTitleFor } from '@/stores/branding'
import { __ } from '@/i18n'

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
    { path: '/', component: () => import('./pages/host/Dashboard.vue'), meta: { section: 'dashboard', title: 'Dashboard' } },
    { path: '/event-types', component: () => import('./pages/host/EventTypes.vue'), meta: { section: 'event-types', title: 'Event types' } },
    { path: '/event-types/new', component: () => import('./pages/host/EventTypeEditor.vue'), meta: { section: 'event-types', title: 'New event type' } },
    { path: '/event-types/:name', component: () => import('./pages/host/EventTypeEditor.vue'), meta: { section: 'event-types', title: 'Event type' } },
    { path: '/availability', component: () => import('./pages/host/Availability.vue'), meta: { section: 'availability', title: 'Availability' } },
    {
      path: '/bookings',
      component: () => import('./pages/host/Bookings.vue'),
      meta: { section: 'bookings', title: 'Bookings' },
      // The detail drawer is the child route; the list stays mounted behind it.
      children: [{ path: ':uid', component: () => import('./components/host/BookingDrawer.vue'), meta: { section: 'bookings', title: 'Booking' } }],
    },
    { path: '/reports', component: () => import('./pages/host/Reports.vue'), meta: { section: 'reports', title: 'Reports' } },
    { path: '/teams', component: () => import('./pages/host/Teams.vue'), meta: { section: 'teams', title: 'Teams' } },
    { path: '/teams/:name', component: () => import('./pages/host/TeamDetail.vue'), meta: { section: 'teams', title: 'Team' } },
    // fe2 (T-35)
    { path: '/people', component: () => import('./pages/host/People.vue'), meta: { section: 'people', title: 'People', admin: true } },
    { path: '/integrations', component: () => import('./pages/host/Integrations.vue'), meta: { section: 'integrations', title: 'Integrations' } },
    // fe2 (T-35)
    { path: '/integrations/log', component: () => import('./pages/host/IntegrationLog.vue'), meta: { section: 'integrations', title: 'Integration log', admin: true } },
    { path: '/settings', component: () => import('./pages/host/Settings.vue'), meta: { section: 'settings', title: 'Settings' } },
    // fe2 (T-36)
    { path: '/branding', component: () => import('./pages/host/Branding.vue'), meta: { section: 'branding', title: 'Branding', admin: true } },
    // fe2 (T-36)
    { path: '/workspace', component: () => import('./pages/host/Workspace.vue'), meta: { section: 'workspace', title: 'Workspace', admin: true } },
    { path: '/forbidden', component: () => import('./components/common/ForbiddenPage.vue'), meta: { title: 'Not allowed' } },
    { path: '/:pathMatch(.*)*', component: () => import('./components/common/NotFoundPage.vue'), meta: { title: 'Page not found' } },
  ],
  scrollBehavior: (to, from, saved) => saved || (to.path === from.path ? undefined : { top: 0 }),
})

router.beforeEach((to) => {
  if (to.meta.admin && !isAdmin()) return { path: '/forbidden', replace: true }
  return true
})

router.afterEach((to) => {
  document.title = pageTitleFor(to.meta.title ? __(to.meta.title) : '')
})
