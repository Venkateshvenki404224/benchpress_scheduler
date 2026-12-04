/// <reference types="vite/client" />

interface Window {
  /** CSRF token written by www/scheduler.py (and www/book.py for a signed-in user). Absent for a Guest. */
  csrf_token?: string
  /** Boot object from the www controllers (plan 40 §3.1). See src/boot.ts. */
  sched_boot?: import('./boot').SchedBoot
  /** Translations Frappe injects for the session language, if any. */
  __messages?: Record<string, string>
}

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<object, object, any>
  export default component
}

declare module '@/design/tailwind.preset.js'
declare module './design/tailwind.preset.js'
