import { act, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'

describe('App shell', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('explains the wait while the backend wakes, then shows it connected', async () => {
    let awake = false
    vi.stubGlobal(
      'fetch',
      vi.fn(() =>
        awake
          ? Promise.resolve(new Response(JSON.stringify({ status: 'ok' })))
          : Promise.reject(new TypeError('Failed to fetch')),
      ),
    )
    render(<App />)
    expect(screen.getByRole('heading', { name: 'A-SDR' })).toBeTruthy()
    expect(screen.getByRole('status').textContent).toContain('Waking up the agents')

    awake = true
    await act(() => vi.advanceTimersByTimeAsync(3_000))
    expect(screen.queryByRole('status')).toBeNull()
    expect(screen.getByText('Connected')).toBeTruthy()
  })

  it('shows the layout with no dead controls', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    render(<App />)
    expect(screen.getByRole('heading', { name: 'Conversation' })).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Agents at work' })).toBeTruthy()
    expect(screen.getByText('Orchestrator')).toBeTruthy()
    expect(screen.queryAllByRole('button')).toHaveLength(0)
    expect(screen.queryAllByRole('textbox')).toHaveLength(0)
  })

  it('never names the model an agent uses (D-032)', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    const { container } = render(<App />)
    expect(container.textContent).not.toMatch(/sonnet|haiku|claude/i)
  })
})
