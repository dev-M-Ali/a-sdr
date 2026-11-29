import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Battlecard } from '../chat/events'
import { BattlecardCard } from './BattlecardCard'

const source = (url: string) => ({
  id: 'S7',
  title: 'About',
  url,
  domain: 'rival.example',
  published: null,
})

const card = (url: string): Battlecard => ({
  prospect: 'Acme',
  competitors: [
    {
      name: 'Rival One',
      website: 'rival.example',
      origin: 'named',
      facts: [
        {
          id: 'C1',
          text: 'Builds data platforms.',
          quote: 'Rival One builds data platforms',
          source: source(url),
        },
      ],
    },
    {
      name: 'Rival Two',
      website: null,
      origin: 'found',
      facts: [
        {
          id: 'C2',
          text: 'Runs a cloud practice.',
          quote: 'Rival Two runs a cloud practice',
          source: source(url),
        },
      ],
    },
  ],
  win_points: [
    { id: 'W1', text: 'SSI ships IoT and AI together.', basis: ['Smart Pods: an IoT product line'] },
  ],
  gaps: ['No pricing found'],
  check: {
    verified: 2,
    total: 3,
    removed: [{ id: 'C3', reason: 'quote not in source' }],
    dropped: [{ id: 'W2', reason: 'names a competitor' }],
  },
})

describe('BattlecardCard', () => {
  it('shows each rival with its tag and facts, the win points, gaps and the check', () => {
    render(<BattlecardCard battlecard={card('https://rival.example/about')} />)
    expect(screen.getByText('Likely competitors for this work')).toBeTruthy()
    expect(screen.getByText('Rival One')).toBeTruthy()
    expect(screen.getByText('named by you')).toBeTruthy()
    expect(screen.getByText('found by search')).toBeTruthy()
    const links = screen.getAllByRole('link', { name: 'rival.example' })
    expect(links.map((a) => a.getAttribute('href'))).toEqual([
      'https://rival.example',
      'https://rival.example/about',
      'https://rival.example/about',
    ])
    expect(screen.getByText('How SSI wins')).toBeTruthy()
    expect(screen.getByText('SSI ships IoT and AI together.')).toBeTruthy()
    expect(screen.getByText("Based on SSI's public profile")).toBeTruthy()
    expect(screen.getByText('Smart Pods: an IoT product line')).toBeTruthy()
    expect(screen.getByText('No pricing found')).toBeTruthy()
    expect(
      screen.getByText(
        /2 of 3 facts verified · 1 removed \(quote not in source\) · 1 rival or win point dropped/,
      ),
    ).toBeTruthy()
  })

  it('never links a non-web source', () => {
    const bad = card('javascript:alert(1)')
    render(<BattlecardCard battlecard={{ ...bad, competitors: [bad.competitors[1]] }} />)
    expect(screen.queryByRole('link')).toBeNull()
  })
})
