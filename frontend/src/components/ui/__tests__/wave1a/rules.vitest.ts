// @vitest-environment jsdom
// Kit wave 1a (plan 40 T-15): the source rules every wave 1a wrapper follows (31 section 2.5.1).
// - a header with the Reka docs link, the APG link (or 'APG: none (reason)') and the keyboard contract;
// - built on Reka (imports reka-ui) and no longer a stub;
// - token utilities only: no care.css class, no Tailwind apply directive, no helper class map imported from a .ts/.js file, no old
//   preset colour name, no dark: colour variant (the tokens switch), no colour literal, no alpha modifier;
// - every popper wrapper (Select, Combobox, Popover, Menu, Tooltip) sets avoidCollisions, collisionPadding 8 and
//   fallbackAxisSideDirection 'start', and registers its open content in popups.ts (31 section 2.5.5).
import { describe, expect, it } from 'vitest'
import UiSelect from '../../UiSelect.vue?raw'
import UiCombobox from '../../UiCombobox.vue?raw'
import UiPopover from '../../UiPopover.vue?raw'
import UiTooltip from '../../UiTooltip.vue?raw'
import UiMenu from '../../UiMenu.vue?raw'
import UiTabs from '../../UiTabs.vue?raw'
import UiSwitch from '../../UiSwitch.vue?raw'
import UiCheckbox from '../../UiCheckbox.vue?raw'
import UiRadioGroup from '../../UiRadioGroup.vue?raw'
import UiTable from '../../UiTable.vue?raw'
import UiBadge from '../../UiBadge.vue?raw'
import UiPanel from '../../UiPanel.vue?raw'
import UiSkeleton from '../../UiSkeleton.vue?raw'
import UiEmptyState from '../../UiEmptyState.vue?raw'
import UiDataState from '../../UiDataState.vue?raw'
import UiSeparator from '../../UiSeparator.vue?raw'
import UiVisuallyHidden from '../../UiVisuallyHidden.vue?raw'
import UiAvatar from '../../UiAvatar.vue?raw'

const FILES: Record<string, string> = {
  UiSelect, UiCombobox, UiPopover, UiTooltip, UiMenu, UiTabs, UiSwitch, UiCheckbox, UiRadioGroup, UiTable, UiBadge,
  UiPanel, UiSkeleton, UiEmptyState, UiDataState, UiSeparator, UiVisuallyHidden, UiAvatar,
}
const REKA_PAGE: Record<string, string> = {
  UiSelect: 'components/select', UiCombobox: 'components/combobox', UiPopover: 'components/popover',
  UiTooltip: 'components/tooltip', UiMenu: 'components/dropdown-menu', UiTabs: 'components/tabs',
  UiSwitch: 'components/switch', UiCheckbox: 'components/checkbox', UiRadioGroup: 'components/radio-group',
  UiTable: 'utilities/primitive', UiBadge: 'utilities/primitive', UiPanel: 'utilities/primitive',
  UiSkeleton: 'utilities/primitive', UiEmptyState: 'utilities/primitive', UiDataState: 'utilities/primitive',
  UiSeparator: 'components/separator', UiVisuallyHidden: 'utilities/visually-hidden', UiAvatar: 'components/avatar',
}
const ALLOWED_MODULES = ['./types', './popups', './trackOpenPopup', './inertOutside', '@/boot', '@/stores/ui', '@/design/brand.js', '@/i18n']
const POPPERS = ['UiSelect', 'UiCombobox', 'UiPopover', 'UiMenu', 'UiTooltip']

const header = (src: string) => src.slice(0, src.indexOf('import '))
const template = (src: string) => src.slice(src.indexOf('<template>'))
/** Every class token written in a template: class="...", and the quoted strings of :class and of class maps. */
function classTokens(src: string): string[] {
  const out: string[] = []
  for (const m of src.matchAll(/\sclass="([^"]*)"/g)) out.push(...m[1].split(/\s+/))
  for (const m of src.matchAll(/:class="([^"]*)"/g)) for (const s of m[1].matchAll(/'([^']*)'/g)) out.push(...s[1].split(/\s+/))
  // class maps in the script (Record<..., string> = { key: '...' })
  for (const m of src.matchAll(/:\s*'([a-z0-9:[\]()_./%&>=,-]+(?: [a-z0-9:[\]()_./%&>=,-]+)+)'/g)) out.push(...m[1].split(/\s+/))
  return out.filter(Boolean)
}
// care.css component classes and the old preset's names (tailwind.preset.js), which T-47 deletes.
const CARE = /^(?:[a-z-]+:)*(form-(input|input-lg|input-sm|label|error|help)|has-error|dropdown-(menu|item|label|sep)|panel(-header|-body|-footer|-title)?|badge(-[a-z-]+)?|table(-hover)?|tabs?|segmented(-item(-active)?)?|tab-count|step|skeleton|btn(-[a-z-]+)?|shadow-bc-[a-z-]+|animate-bc-[a-z]+|z-bc-[a-z]+|max-w-bc-[a-z]+|h-bc-[a-z]+)$/
const OLD_COLOUR = /^(?:[a-z-]+:)*(bg|text|border|ring|ring-offset|fill|stroke|divide|outline)-(primary|secondary|surface|subtle|canvas|white|black|dark|ink-(muted|faint|disabled)|line-strong|danger-(bg|solid|light)|warning(-[a-z]+)?|success(-[a-z]+)?|info(-[a-z]+)?|bc-[a-z-]+|brand(-[a-z]+)?)$/

describe('wave 1a source rules', () => {
  for (const [name, src] of Object.entries(FILES)) {
    describe(name, () => {
      it('has the Reka link, an APG line and a keyboard line in its header, and is not a stub', () => {
        const h = header(src)
        expect(h).toContain('https://reka-ui.com/docs/' + REKA_PAGE[name])
        expect(h).toMatch(/APG: (https:\/\/www\.w3\.org\/WAI\/ARIA\/apg\/|none \()/)
        expect(h).toMatch(/Keyboard: /)
        expect(src).not.toMatch(/STUB/)
        expect(src).toMatch(/from 'reka-ui'/)
      })
      it('uses token utilities only', () => {
        const tokens = classTokens(template(src)).concat(classTokens(src))
        expect(tokens.filter((t) => CARE.test(t)), 'care.css class').toEqual([])
        expect(tokens.filter((t) => OLD_COLOUR.test(t)), 'old preset colour').toEqual([])
        expect(tokens.filter((t) => /^dark:/.test(t)), 'dark: variant').toEqual([])
        expect(tokens.filter((t) => /^(?:[a-z-]+:)*(bg|text|border|ring)-[a-z0-9-]+\/\d+$/.test(t)), 'alpha modifier').toEqual([])
        expect(src).not.toMatch(/\x40apply/) // the directive, written so a grep of the source finds no copy of it
        expect(src).not.toMatch(/#[0-9a-fA-F]{3,8}\b(?![\w-])/)
        expect(src).not.toMatch(/\b(rgb|hsl|oklch)\(/)
        expect(src).not.toMatch(/tailwind\.preset|toneClasses/)
        // No class map comes from a .ts or .js module: the only script modules a wave 1a file reads are these.
        const mods = [...src.matchAll(/from '([^']+)'/g)].map((m) => m[1]).filter((m) => !/^(vue|vue-router|reka-ui)$/.test(m) && !m.endsWith('.vue'))
        expect(mods.filter((m) => !ALLOWED_MODULES.includes(m)), 'script module').toEqual([])
        expect(src).not.toMatch(new RegExp('v-' + 'html')) // spelled apart: the server's raw-HTML scan reads test files too
      })
    })
  }

  for (const name of POPPERS) {
    it(`${name} defaults to avoidCollisions, collisionPadding 8 and fallbackAxisSideDirection 'start'`, () => {
      const src = FILES[name]
      expect(src).toContain(':avoid-collisions="true"')
      expect(src).toContain(':collision-padding="8"')
      expect(src).toContain('fallback-axis-side-direction="start"')
      expect(src).toMatch(/trackOpenPopup\(\(\) => open\.value, \(\) => content\.value\)/)
    })
  }
})
