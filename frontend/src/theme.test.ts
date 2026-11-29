/// <reference types="node" />
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { applyTheme, colors, gradients, themeVariables } from './theme'

/** WCAG relative luminance of a #RRGGBB colour. */
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

const contrast = (a: string, b: string) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

describe('theme', () => {
  it('exposes every token as a CSS variable', () => {
    const vars = themeVariables()
    expect(vars['--accent']).toBe(colors.accent)
    expect(vars['--card-border']).toBe(colors.cardBorder)
    expect(vars['--font-mono']).toContain('IBM Plex Mono')
    expect(vars['--gradient-metal']).toBe(gradients.metal)
    expect(vars['--shadow-ball-glow']).toContain('drop-shadow')
  })

  it("keeps the orchestrator's subtext readable on both ends of the hub gradient (4.5:1)", () => {
    expect(contrast(colors.hubSubtext, colors.hubTop)).toBeGreaterThanOrEqual(4.5)
    expect(contrast(colors.hubSubtext, colors.hubBottom)).toBeGreaterThanOrEqual(4.5)
    expect(contrast(colors.hubText, colors.hubTop)).toBeGreaterThanOrEqual(4.5)
  })

  it('applies the variables to the root element', () => {
    applyTheme()
    expect(document.documentElement.style.getPropertyValue('--bg')).toBe(colors.bg)
  })

  it('keeps raw colours out of component styles (ui.md: one tokens file)', () => {
    const src = join(process.cwd(), 'src') // Vitest runs from frontend/
    const cssFiles = readdirSync(src, { recursive: true, encoding: 'utf8' }).filter((file) =>
      file.endsWith('.css'),
    )
    expect(cssFiles.length).toBeGreaterThan(0)
    for (const file of cssFiles) {
      const css = readFileSync(join(src, file), 'utf8')
      expect(css, file).not.toMatch(/#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/)
    }
  })
})
