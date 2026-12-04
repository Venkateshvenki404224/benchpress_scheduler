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
