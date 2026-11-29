import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Handoff } from '../chat/events'
import { GraphPanel } from './GraphPanel'

const handoff = (n: number, job: string): Handoff => ({
  callId: `c${n}`,
  agent: 'emailer',
  job,
  status: 'ok',
  result: 'Checks passed',
})

describe('GraphPanel', () => {
  it('shows each handoff, so two emails in one run are two jobs', () => {
    render(
      <GraphPanel
        running={false}
        writing={false}
        plan={[]}
        tools={[]}
        handoffs={[handoff(1, 'Write to Sam at Coris'), handoff(2, 'Write to Paya at Coris')]}
      />,
    )
    expect(screen.getByText('Write to Sam at Coris')).toBeTruthy()
    expect(screen.getByText('Write to Paya at Coris')).toBeTruthy()
    expect(screen.getAllByText('Emailer')).toHaveLength(2)
  })

  it("lists the Lead Finder's own tool calls under its node, not the orchestrator's", () => {
    render(
      <GraphPanel
        running
        writing={false}
        plan={[]}
        tools={[
          { callId: 't1', tool: 'web_search', agent: 'main', summary: 'Acme news', status: 'ok' },
          {
            callId: 't2',
            tool: 'lead_lookup',
            agent: 'lead_finder',
            summary: 'Looking up decision-makers at acme.example',
            status: 'working',
          },
        ]}
        handoffs={[
          { callId: 'h1', agent: 'lead_finder', job: 'Find a decision-maker at Acme', status: 'working' },
        ]}
      />,
    )
    expect(screen.getByText('Lead Finder')).toBeTruthy()
    const own = screen.getByRole('list', { name: 'Lead Finder tool calls' })
    expect(own.textContent).toContain('Looking up decision-makers')
    const main = screen.getByRole('list', { name: 'Tool calls' })
    expect(main.textContent).toContain('Acme news')
    expect(main.textContent).not.toContain('Looking up')
    expect(screen.getByText(/Now: Lead Finder: Looking up/)).toBeTruthy()
  })

  it('shows the Competitor Analyst with its own searches, amber when it needs input', () => {
    render(
      <GraphPanel
        running={false}
        writing={false}
        plan={[]}
        tools={[
          {
            callId: 't1',
            tool: 'web_search',
            agent: 'competitor_analyst',
            summary: 'Acme competitors',
            status: 'ok',
          },
        ]}
        handoffs={[
          {
            callId: 'h1',
            agent: 'competitor_analyst',
            job: "Battlecard: Acme's likely competitors",
            status: 'needs_input',
            result: "Couldn't verify any competitor for Acme this time.",
          },
        ]}
      />,
    )
    expect(screen.getByText('Competitor Analyst')).toBeTruthy()
    expect(screen.getByText('needs input')).toBeTruthy()
    const own = screen.getByRole('list', { name: 'Competitor Analyst tool calls' })
    expect(own.textContent).toContain('Acme competitors')
    expect(screen.queryByRole('list', { name: 'Tool calls' })).toBeNull()
  })
})
