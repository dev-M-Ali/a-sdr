import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Brief, SourceCheck } from '../chat/events'
import { BriefCard } from './BriefCard'

const source = (url: string) => ({
  id: 'S1',
  title: 'About',
  url,
  domain: 'example.com',
  published: null,
})

const brief: Brief = {
  company: 'Example Co',
  website: 'example.com',
  about: [{ id: 'F1', text: 'Sells widgets.', quote: 'We sell widgets', source: source('https://example.com/about') }],
  signals: [
    {
      id: 'G1',
      kind: 'funding',
      date: '2026-10-01',
      text: 'Raised a Series B.',
      quote: 'raised a Series B',
      source: source('javascript:alert(1)'),
    },
  ],
  fit: {
    explanation: 'They are hiring engineers.',
    based_on: ['F1', 'G1'],
    verdict: 'strong',
    ssi_services: ['Software development'],
  },
  angle: 'Ask about the new team.',
  gaps: ['No headcount found.'],
}

const check: SourceCheck = {
  verified: 2,
  total: 3,
  removed: [{ id: 'F2', reason: 'quote not found in the source' }],
}

describe('BriefCard', () => {
  it('renders the brief like a report, every fact with its source', () => {
    render(<BriefCard brief={brief} check={check} />)
    expect(screen.getByRole('heading', { name: 'Example Co' })).toBeTruthy()
    expect(screen.getByText('Strong fit')).toBeTruthy()
    expect(screen.getByText('Funding · 2026-10-01')).toBeTruthy()
    expect(screen.getByText('Software development')).toBeTruthy()
    expect(screen.getByText('No headcount found.')).toBeTruthy()
    expect(
      screen.getByText(
        'Source check: 2 of 3 facts verified · 1 removed (quote not found in the source)',
      ),
    ).toBeTruthy()
  })

  it('marks an updated brief and the items its update added', () => {
    const added = { ...brief.about[0], id: 'F2', text: 'Revenue was 80 million euros.', new: true }
    const { container } = render(
      <BriefCard brief={{ ...brief, about: [...brief.about, added] }} check={check} updated />,
    )
    expect(screen.getByText('Updated')).toBeTruthy()
    expect(screen.getAllByText('New')).toHaveLength(1)
    expect(container.querySelector('li')?.textContent).not.toContain('New') // F1 was there before
  })

  it('shows no update marks on a freshly researched brief', () => {
    render(<BriefCard brief={brief} check={check} />)
    expect(screen.queryByText('Updated')).toBeNull()
    expect(screen.queryByText('New')).toBeNull()
  })

  it('links only web sources, opening them safely in a new tab', () => {
    render(<BriefCard brief={brief} check={check} />)
    const links = screen.getAllByRole('link')
    expect(links.map((a) => a.getAttribute('href'))).toEqual([
      'https://example.com',
      'https://example.com/about',
    ])
    for (const link of links) {
      expect(link.getAttribute('rel')).toBe('noopener noreferrer')
      expect(link.getAttribute('target')).toBe('_blank')
    }
  })
})
