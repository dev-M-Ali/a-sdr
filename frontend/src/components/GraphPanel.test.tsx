import { fireEvent, render, screen, within } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Handoff, ToolCall } from '../chat/events'
import { GraphPanel } from './GraphPanel'

const search = (n: number, agent: string, over: Partial<ToolCall> = {}): ToolCall => ({
  callId: `t${n}`,
  tool: 'web_search',
  agent,
  summary: `Search ${n}`,
  status: 'ok',
  result: `${n} results`,
  ...over,
})

const graph = (tools: ToolCall[] = [], handoffs: Handoff[] = [], running = false) =>
  render(
    <GraphPanel running={running} writing={false} plan={[]} tools={tools} handoffs={handoffs} />,
  )

describe('GraphPanel', () => {
  it('shows every built agent, idle, with its tools at ×0, and no unbuilt agent', () => {
    graph()
    for (const name of ['Lead Finder', 'Competitor Analyst', 'Emailer', 'Timers'])
      expect(screen.getByRole('group', { name })).toBeTruthy()
    expect(screen.getAllByText('ready')).toHaveLength(3)
    const lead = screen.getByRole('list', { name: 'Lead Finder tool calls' })
    expect(lead.textContent).toContain('lead_lookup ×0')
    expect(lead.textContent).toContain('web_search ×0')
    // A ×0 chip has nothing to open.
    expect(within(lead).queryByRole('button')).toBeNull()
    expect(screen.queryByText(/Social Media/)).toBeNull()
  })

  it("counts an agent's calls on one chip under it, and the chip opens their details", () => {
    graph(
      [search(1, 'main'), search(2, 'competitor_analyst'), search(3, 'competitor_analyst')],
      [
        {
          callId: 'h1',
          agent: 'competitor_analyst',
          job: 'Battlecard for Acme',
          status: 'ok',
          result: '4/4 facts verified',
        },
      ],
    )
    const own = screen.getByRole('list', { name: 'Competitor Analyst tool calls' })
    const chip = within(own).getByRole('button', { name: 'web_search, 2 calls' })
    expect(chip.getAttribute('aria-expanded')).toBe('false')
    expect(screen.getByText('Battlecard for Acme')).toBeTruthy()
    expect(screen.getByText('4/4 facts verified')).toBeTruthy()

    fireEvent.click(chip)
    const details = screen.getByRole('region', { name: 'web_search calls' })
    expect(details.textContent).toContain('Search 3')
    expect(details.textContent).toContain('Search 2')
    expect(details.textContent).not.toContain('Search 1') // the orchestrator's own search
    expect(chip.getAttribute('aria-expanded')).toBe('true')

    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('region', { name: 'web_search calls' })).toBeNull()
    expect(document.activeElement).toBe(chip)
  })

  it('closes the popover on a click elsewhere, and never shows it again in a new run', () => {
    const calls = [search(1, 'lead_finder'), search(2, 'lead_finder')]
    const view = graph(calls)
    const chip = screen.getByRole('button', { name: 'web_search, 2 calls' })
    fireEvent.click(chip)
    expect(screen.getByRole('region', { name: 'web_search calls' })).toBeTruthy()
    fireEvent.pointerDown(document.body)
    expect(screen.queryByRole('region', { name: 'web_search calls' })).toBeNull()

    fireEvent.click(chip)
    // A new message clears the calls; the same tool called again must not reopen the old popover.
    view.rerender(
      <GraphPanel running writing={false} plan={[]} tools={[]} handoffs={[]} />,
    )
    view.rerender(
      <GraphPanel running writing={false} plan={[]} tools={[search(9, 'lead_finder')]} handoffs={[]} />,
    )
    expect(screen.queryByRole('region', { name: 'web_search calls' })).toBeNull()
    expect(
      screen.getByRole('button', { name: 'web_search, 1 call' }).getAttribute('aria-expanded'),
    ).toBe('false')
  })

  it("draws the working agent's job arrow as the live tube with two balls of light", () => {
    const { container } = graph(
      [],
      [{ callId: 'h1', agent: 'emailer', job: 'Write to Sam', status: 'working' }],
      true,
    )
    expect(container.querySelectorAll('circle[class*="ball"]')).toHaveLength(2)
    expect(container.querySelectorAll('[class*="live"]')).toHaveLength(1)
  })

  it("says a job that ended without a result didn't finish", () => {
    graph(
      [search(1, 'competitor_analyst', { status: 'failed', result: undefined })],
      [{ callId: 'h1', agent: 'competitor_analyst', job: 'Battlecard', status: 'failed' }],
    )
    expect(screen.getByText("couldn't finish")).toBeTruthy()
    expect(screen.getByText("didn't finish")).toBeTruthy()
    expect(screen.queryByText('on its way…')).toBeNull()
  })

  it('keeps one node per agent and counts its jobs', () => {
    graph(
      [],
      [
        { callId: 'h1', agent: 'emailer', job: 'Write to Sam', status: 'ok', result: 'Sent' },
        { callId: 'h2', agent: 'emailer', job: 'Write to Paya', status: 'ok', result: 'Sent' },
      ],
    )
    expect(screen.getAllByText('Emailer')).toHaveLength(1)
    expect(screen.getByText('done · 2 jobs')).toBeTruthy()
    expect(screen.getByText('Write to Paya')).toBeTruthy()
  })

  it('shows the working agent with its pending result, and keeps the "Now:" line', () => {
    graph(
      [
        {
          callId: 't1',
          tool: 'lead_lookup',
          agent: 'lead_finder',
          summary: 'Looking up decision-makers',
          status: 'working',
        },
      ],
      [{ callId: 'h1', agent: 'lead_finder', job: 'Find a decision-maker', status: 'working' }],
      true,
    )
    expect(within(screen.getByRole('group', { name: 'Lead Finder' })).getByText('working')).toBeTruthy()
    expect(screen.getByText('on its way…')).toBeTruthy()
    expect(screen.getByText(/Now: Lead Finder: Looking up/)).toBeTruthy()
  })

  it('zooms in and out within its limits, and Fit resets', () => {
    graph()
    const stage = screen.getByTestId('graph-stage')
    const button = (name: string) => screen.getByRole('button', { name }) as HTMLButtonElement
    expect(stage.style.transform).toBe('scale(1)')
    expect(button('Fit to panel').disabled).toBe(true)
    for (let i = 0; i < 10; i++) fireEvent.click(button('Zoom in'))
    expect(stage.style.transform).toBe('scale(1.6)')
    expect(button('Zoom in').disabled).toBe(true)
    fireEvent.click(button('Fit to panel'))
    expect(stage.style.transform).toBe('scale(1)')
    for (let i = 0; i < 10; i++) fireEvent.click(button('Zoom out'))
    expect(stage.style.transform).toBe('scale(0.6)')
    expect(button('Zoom out').disabled).toBe(true)
  })

  it('shows a plain line instead of blanking the app if the graph fails to draw', () => {
    const quiet = vi.spyOn(console, 'error').mockImplementation(() => {})
    graph(null as unknown as ToolCall[], [], true)
    expect(screen.getByText(/The graph couldn't be drawn/)).toBeTruthy()
    expect(screen.getByRole('heading', { name: 'Plan' })).toBeTruthy()
    quiet.mockRestore()
  })
})
