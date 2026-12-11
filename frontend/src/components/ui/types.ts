// Types shared by the base components (R-05).
export interface UiMenuItem {
  key?: string
  label: string
  icon?: string
  /** Small picture (an app logo) shown in place of `icon`. */
  image?: string
  hint?: string
  title?: string
  testid?: string
  checked?: boolean
  disabled?: boolean
  onSelect?: () => void
}
export interface UiMenuGroup {
  label?: string
  /** Items render as menuitemradio with aria-checked = item.checked. */
  radio?: boolean
  items: UiMenuItem[]
  footnote?: string
}
export interface UiColumn {
  key: string
  label: string
  align?: 'left' | 'right' | 'center'
  /** Tabular figures ("BC Figures"). */
  num?: boolean
  class?: string
}

/** Control size (plan 40 section 8.4 rule 9): `touch` is a 44 px target, the default on guest pages and under
 *  (pointer: coarse); desktop sizes are 32, 36 and 40 px. */
export type UiSize = 'sm' | 'md' | 'lg' | 'touch'

/** The six states of a data screen, through UiDataState (plan 40 section 4.3; 31 section 2.5.6). */
export type UiDataStatus = 'loading' | 'empty' | 'error' | 'forbidden' | 'offline' | 'ready'
