// The sign-in shell (kind 'auth'): /login (also "/" for a signed-out visitor while the product page is off),
// /update-password and /welcome. The server says which page this is (boot.page, auth_pages.py), so one catch-all
// route renders AuthPage; the sign-in page's own views follow the hash (#login, #signup, #forgot), as Frappe's do.
import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory('/'),
  routes: [{ path: '/:pathMatch(.*)*', component: () => import('./pages/auth/AuthPage.vue'), meta: { bare: true } }],
  // The views are hash states of one page, not anchors: never scroll for them.
  scrollBehavior: () => false,
})
