/// <reference types="node" />
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { applyTheme, colors, themeVariables } from './theme'

describe('theme', () => {
  it('exposes every token as a CSS variable', () => {
    const vars = themeVariables()
    expect(vars['--accent']).toBe(colors.accent)
    expect(vars['--card-border']).toBe(colors.cardBorder)
    expect(vars['--font-mono']).toContain('IBM Plex Mono')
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
