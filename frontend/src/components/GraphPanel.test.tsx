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
})
