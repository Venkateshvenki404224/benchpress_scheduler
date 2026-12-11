// Types for brand.js (plain ESM). OKLCH token layer added in T-08 (plan 40 D-16); DESIGN.md tenant rule in T-12.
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
/** brand-defaults.json `surfaces`: the grounds and ink of each mode in sRGB hex (= tokens.css). */
export const SURFACES: Record<'light' | 'dark', { paper: string; 'paper-2': string; sunk: string; ink: string }>
/** Text on the accent fill when it reaches 4.5:1 (brand-defaults.json on_fill). */
export const ON_FILL: string
export function hexToRgb(hex: string): [number, number, number] | null
export function rgbToHex(rgb: [number, number, number]): string
export function mix(a: string, b: string, t: number): string
export function luminance(hex: string): number
export function contrast(a: string, b: string): number
export function toward(hex: string, target: string, bg: string, min: number): string
export function brandPalette(primary: string, mode?: 'light' | 'dark'): Palette
export function brandCss(branding?: BrandingInput): string
/** OKLCH colour: l in 0..1, c chroma, h hue in degrees. */
export interface Oklch {
  l: number
  c: number
  h: number
}
/** The tenant token names brand.js writes (plan 40 section 2.3, accent group). */
export type BrandTokenName =
  | '--color-accent'
  | '--color-accent-ink'
  | '--color-accent-text'
  | '--color-accent-soft'
  | '--color-accent-strong'
  | '--color-focus'
  | '--color-ramp-1'
  | '--color-ramp-2'
  | '--color-ramp-3'
  | '--color-ramp-4'
  | '--color-ramp-5'
export function hexToOklch(hex: string): Oklch | null
export function oklchToRgb(lch: Oklch): [number, number, number]
export function inGamut(lch: Oklch): boolean
export function oklchToHex(lch: Oklch): string
export function parseOklch(text: string): Oklch | null
/** '#RRGGBB' -> 'oklch(L% C H)', 5/5/3 decimals; '' for a bad hex. */
export function oklchCss(hex: string): string
export const RAMP_STEPS: Record<'light' | 'dark', number[]>
/** Tenant tokens of one mode in sRGB hex. */
export function brandTokens(primary: string, mode?: 'light' | 'dark'): Record<BrandTokenName, string>
/** Tenant tokens of one mode as oklch() CSS values. */
export function brandVars(primary: string, mode?: 'light' | 'dark'): Record<BrandTokenName, string>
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
