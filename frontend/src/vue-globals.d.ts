// Template global installed by i18n.ts (installI18n): {{ __('Save') }}.
import 'vue'

declare module 'vue' {
  interface ComponentCustomProperties {
    /** Translate: __('Save'), __('Hello {0}', [name]), __('Book', null, 'verb'). */
    __: (text: string, args?: unknown[] | null, context?: string) => string
  }
}
