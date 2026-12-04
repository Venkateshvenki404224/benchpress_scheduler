// Types for brand.js (a verbatim copy of design/reskin/theme/brand.js, plain ESM). R-05.
export interface BrandingInput {
  organisation_name?: string
  short_name?: string
  logo?: string
  logo_dark?: string
  favicon?: string
  primary_color?: string
  accent_color?: string
}
export interface BranchLike {
  company: string
  label: string
  abbr?: string
}
export interface Palette {
  fill: string
  fg: string
  text: string
  light: string
  strong: string
  ring: string
}
export type ThemeMode = 'light' | 'dark' | 'system'

export const DEFAULT_BRANDING: Required<Pick<BrandingInput, 'organisation_name' | 'short_name' | 'logo' | 'logo_dark' | 'favicon' | 'primary_color' | 'accent_color'>>
export const SURFACES: Record<'light' | 'dark', { canvas: string; surface: string; subtle: string; ink: string }>
export function hexToRgb(hex: string): [number, number, number] | null
export function rgbToHex(rgb: [number, number, number]): string
export function mix(a: string, b: string, t: number): string
export function luminance(hex: string): number
export function contrast(a: string, b: string): number
export function toward(hex: string, target: string, bg: string, min: number): string
export function triplet(hex: string): string
export function brandPalette(primary: string, mode?: 'light' | 'dark'): Palette
export function brandCss(branding?: BrandingInput): string
export function initialsOf(name: string): string
export function shortNameOf(b: BrandingInput | null | undefined): string
export function markOf(b: BrandingInput | null | undefined): string
export function logoOf(b: BrandingInput | null | undefined, dark?: boolean): string
export function branchLabel(branch: BranchLike | null | undefined, organisationName?: string): string
export function applyBranding<T extends BrandingInput>(branding?: T, doc?: Document): T & typeof DEFAULT_BRANDING
export const THEME_KEY: string
export function storedTheme(): ThemeMode
export function applyTheme(mode?: ThemeMode, opts?: { remember?: boolean; doc?: Document }): boolean
export function initTheme(): void
