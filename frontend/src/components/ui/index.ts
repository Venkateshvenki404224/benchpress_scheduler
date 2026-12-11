// Benchpress Scheduler component kit: the only source of controls (plan 40 section 4.2, D-03).
// The rule: use a Ui* component; never a native control with classes.
//   import { UiButton, UiDialog, UiSelect } from '@/components/ui'
// Every Ui* is built on a Reka UI primitive (https://reka-ui.com); only this folder imports reka-ui. A screen that
// needs a control not listed here asks sdev in docs/ui-redesign/build-messages.md; it is never hand-made in a page.
// README.md has one row per component (Reka link, APG pattern, keyboard contract) and the recorded exceptions
// (exceptions.json).

// Wave 0a (T-10, sdev)
export { default as UiProvider } from './UiProvider.vue'
export { default as UiButton } from './UiButton.vue'
export { default as UiLink } from './UiLink.vue'
export { default as UiDialog } from './UiDialog.vue'
export { default as UiAlertDialog } from './UiAlertDialog.vue'
export { default as UiDrawer } from './UiDrawer.vue'
export { default as UiToaster } from './UiToaster.vue'

// Wave 0b (T-11, fe1)
export { default as UiForm } from './UiForm.vue'
export { default as UiField } from './UiField.vue'
export { default as UiInput } from './UiInput.vue'
export { default as UiTextarea } from './UiTextarea.vue'

// Wave 1b (T-17, fe2)
export { default as UiCalendar } from './UiCalendar.vue'
export { default as UiToggleGroup } from './UiToggleGroup.vue'
export { default as UiCollapsible } from './UiCollapsible.vue'
export { default as UiListbox } from './UiListbox.vue'
export { default as UiStepper } from './UiStepper.vue'

// Wave 2 (T-13, sdev)
export { default as UiNumberField } from './UiNumberField.vue'
export { default as UiFileField } from './UiFileField.vue'
export { default as UiColorField } from './UiColorField.vue'
export type { UiSwatch, UiPalette } from './UiColorField.vue'
export { default as UiPagination } from './UiPagination.vue'

// Wave 1a (T-15, sdev)
export { default as UiSelect } from './UiSelect.vue'
export type { UiSelectOption } from './UiSelect.vue'
export { default as UiCombobox } from './UiCombobox.vue'
export type { UiComboOption } from './UiCombobox.vue'
export { default as UiPopover } from './UiPopover.vue'
export { default as UiCoachMark } from './UiCoachMark.vue'
export { default as UiTooltip } from './UiTooltip.vue'
export { default as UiMenu } from './UiMenu.vue'
export { default as UiTabs } from './UiTabs.vue'
export type { UiTab } from './UiTabs.vue'
export { default as UiSwitch } from './UiSwitch.vue'
export { default as UiCheckbox } from './UiCheckbox.vue'
export { default as UiRadioGroup } from './UiRadioGroup.vue'
export type { UiRadioOption } from './UiRadioGroup.vue'
export { default as UiTable } from './UiTable.vue'
export { default as UiBadge } from './UiBadge.vue'
export { default as UiPanel } from './UiPanel.vue'
export { default as UiSkeleton } from './UiSkeleton.vue'
export { default as UiEmptyState } from './UiEmptyState.vue'
export { default as UiDataState } from './UiDataState.vue'
export { stateOf, failureState, OFFLINE_STATUSES } from './UiDataState.vue'
export type { UiResourceLike } from './UiDataState.vue'
export { default as UiSeparator } from './UiSeparator.vue'
export { default as UiVisuallyHidden } from './UiVisuallyHidden.vue'
export { default as UiAvatar } from './UiAvatar.vue'

// Assignment rules (A-11, sdev)
export { default as UiOrderedList } from './UiOrderedList.vue'

export type { UiMenuGroup, UiMenuItem, UiColumn, UiSize, UiDataStatus } from './types'
export { toast } from '@/lib/toast'
