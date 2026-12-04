// Vitest setup: the template global __() that installI18n() provides at runtime.
import { config } from '@vue/test-utils'
import { __ } from '@/i18n'

config.global.mocks = { __ }

// jsdom has no layout: stub what reka-ui calls.
if (typeof Element !== 'undefined') {
  Element.prototype.scrollIntoView ??= function () {}
  globalThis.ResizeObserver ??= class {
    observe() {}
    unobserve() {}
    disconnect() {}
  } as unknown as typeof ResizeObserver
}
