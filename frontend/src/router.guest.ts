// Booking page routes, mounted under /book (no login). fe2 adds the real routes (additive only):
// /:host, /:host/:event, /team/:team/:event, /r (token in the hash), /e/... (embed). Until then every path shows
// our own placeholder, never Frappe's 404.
import { createRouter, createWebHistory } from 'vue-router'
import { pageTitleFor } from '@/stores/branding'

const pages = import.meta.glob('./pages/guest/*.vue')
const page = (name: string) => pages[`./pages/guest/${name}.vue`] ?? pages['./pages/guest/GuestHome.vue']

export const router = createRouter({
  history: createWebHistory('/book/'),
  routes: [
    // fe2 (T-32), additive. Later guest pages (booking, manage) are picked up from pages/guest/ by file name, so a
    // page that does not exist yet falls back to the placeholder instead of breaking the build.
    { path: '/:host', component: page('HostPage'), meta: { bare: true } },
    { path: '/e/:host', component: page('HostPage'), meta: { bare: true, embed: true } },
    { path: '/:host/:event', component: page('BookingPage'), meta: { bare: true } },
    { path: '/e/:host/:event', component: page('BookingPage'), meta: { bare: true, embed: true } },
    { path: '/team/:team/:event', component: page('BookingPage'), meta: { bare: true } },
    { path: '/e/team/:team/:event', component: page('BookingPage'), meta: { bare: true, embed: true } },
    // T-40 (qa), additive: the host app and Copy link hand out /book/<route_key> = /book/h/<host>/<event> and
    // /book/t/<team>/<event> (api/host.py url). Those must open the same pages as the short forms.
    { path: '/h/:host', component: page('HostPage'), meta: { bare: true } },
    { path: '/e/h/:host', component: page('HostPage'), meta: { bare: true, embed: true } },
    { path: '/h/:host/:event', component: page('BookingPage'), meta: { bare: true } },
    { path: '/e/h/:host/:event', component: page('BookingPage'), meta: { bare: true, embed: true } },
    { path: '/t/:team/:event', component: page('BookingPage'), meta: { bare: true } },
    { path: '/e/t/:team/:event', component: page('BookingPage'), meta: { bare: true, embed: true } },
    { path: '/r', component: page('ManageBooking'), meta: { bare: true } },
    { path: '/e/r', component: page('ManageBooking'), meta: { bare: true, embed: true } },
    { path: '/:pathMatch(.*)*', component: () => import('./pages/guest/GuestHome.vue'), meta: { bare: true } },
  ],
})

router.afterEach(() => {
  document.title = pageTitleFor('')
})
