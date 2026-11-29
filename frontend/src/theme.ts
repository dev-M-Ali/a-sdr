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
  // The agent graph's metal and glow (D-021: the graph alone uses them).
  metalDark: '#132817',
  metalDeep: '#17301D',
  metalBright: '#9CC79A',
  metalShine: '#F2FAF0',
  metalLight: '#4B8352',
  metalDim: '#9DB99E',
  metalShadow: '#142A19',
  metalMoss: '#5E9363',
  metalPale: '#A9CDA6',
  metalNight: '#1E3B25',
  metalDimMid: '#8FAE90',
  metalDimPale: '#D3E3CF',
  hubTop: '#335C3B',
  hubBottom: '#23412A',
  ballCore: '#FFFFFF',
  ballMid: '#DDF8D6',
  ballEdge: '#9ED89A',
} as const

/** Graph only: card borders (working and done / idle) and the orchestrator's fill. */
export const gradients = {
  metal: `linear-gradient(115deg, ${colors.metalDeep} 0%, ${colors.accent} 18%, ${colors.metalBright} 32%, ${colors.hub} 46%, ${colors.metalShadow} 58%, ${colors.metalMoss} 74%, ${colors.metalPale} 86%, ${colors.metalNight} 100%)`,
  metalDim: `linear-gradient(115deg, ${colors.metalDim} 0%, ${colors.cardBorder} 30%, ${colors.metalDimMid} 55%, ${colors.metalDimPale} 80%, ${colors.metalDim} 100%)`,
  hub: `linear-gradient(160deg, ${colors.hubTop}, ${colors.hubBottom})`,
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

/** Raised surfaces: the timers panel and toast (M5); the graph's cards, glow and balls of light. */
export const shadows = {
  raised: '0 12px 32px rgb(24 34 26 / 15%)',
  card: '0 6px 14px rgb(24 34 26 / 8%)',
  hub: '0 10px 22px rgb(24 34 26 / 22%)',
  /** The working agent's halo: a dark ring, a strong inner glow and two widening blooms. */
  glow: '0 0 0 3px rgb(76 131 82 / 95%), 0 0 14px 5px rgb(76 150 82 / 90%), 0 0 34px 12px rgb(96 190 96 / 70%), 0 0 64px 22px rgb(140 225 130 / 45%)',
  /** `filter` values: the live tube's shadow, and the glow of a ball of light outside it. */
  tube: 'drop-shadow(1.5px 1px 1.5px rgb(24 34 26 / 28%))',
  ballGlow: 'drop-shadow(0 0 3px rgb(225 255 215 / 95%)) drop-shadow(0 0 8px rgb(140 225 130 / 85%))',
} as const

const toKebab = (name: string) => name.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)

/**
 * Every token as a CSS variable: `colors.cardBorder` → `--card-border`, `fonts.mono` → `--font-mono`,
 * `gradients.metal` → `--gradient-metal`.
 */
export function themeVariables(): Record<string, string> {
  const vars: Record<string, string> = {}
  for (const [name, value] of Object.entries(colors)) vars[`--${toKebab(name)}`] = value
  for (const [name, value] of Object.entries(fonts)) vars[`--font-${name}`] = value
  for (const [name, value] of Object.entries(radii)) vars[`--radius-${name}`] = value
  for (const [name, value] of Object.entries(shadows)) vars[`--shadow-${toKebab(name)}`] = value
  for (const [name, value] of Object.entries(gradients)) vars[`--gradient-${toKebab(name)}`] = value
  return vars
}

export function applyTheme(root: HTMLElement = document.documentElement): void {
  for (const [name, value] of Object.entries(themeVariables())) root.style.setProperty(name, value)
}
