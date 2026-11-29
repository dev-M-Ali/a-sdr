/**
 * The single source of every theme value (ui.md, "Theme": Sage, D-021).
 * Components use these only through CSS variables (`var(--accent)`), never raw values.
 * Changing the theme means editing this file.
 */
export const colors = {
  bg: '#F7FAF6',
  panel: '#F1F6EF',
  floor: '#E8F0E6',
  grid: '#DCE8D9',
  card: '#FFFFFF',
  cardBorder: '#C9DCC5',
  line: '#DDE8DA',
  ink: '#18221A',
  body: '#34413A',
  muted: '#56635A',
  accent: '#3E7045',
  accentSoft: '#E1EEDD',
  hub: '#2E5234',
  hubText: '#FFFFFF',
  hubSubtext: '#BAD6B5',
  edge: '#6C9F6D',
  edgeFaint: '#88B586',
  ring: '#BAD6B5',
  warn: '#B4651E',
  warnText: '#9A4A14',
} as const

export const fonts = {
  sans: "'Inter Variable', 'Inter', system-ui, sans-serif",
  mono: "'IBM Plex Mono', ui-monospace, monospace",
} as const

export const radii = {
  small: '6px',
  card: '12px',
  pill: '999px',
} as const

/** Raised surfaces only: the timers panel and toast (M5), a soft ink-tinted shadow. */
export const shadows = {
  raised: '0 12px 32px rgb(24 34 26 / 15%)',
} as const

const toKebab = (name: string) => name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)

/** Every token as a CSS variable: `colors.cardBorder` → `--card-border`, `fonts.mono` → `--font-mono`. */
export function themeVariables(): Record<string, string> {
  const vars: Record<string, string> = {}
  for (const [name, value] of Object.entries(colors)) vars[`--${toKebab(name)}`] = value
  for (const [name, value] of Object.entries(fonts)) vars[`--font-${name}`] = value
  for (const [name, value] of Object.entries(radii)) vars[`--radius-${name}`] = value
  for (const [name, value] of Object.entries(shadows)) vars[`--shadow-${name}`] = value
  return vars
}

export function applyTheme(root: HTMLElement = document.documentElement): void {
  for (const [name, value] of Object.entries(themeVariables())) root.style.setProperty(name, value)
}
