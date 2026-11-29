import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { LeadsResult } from '../chat/events'
import { LeadsCard } from './LeadsCard'

const leads = (url: string): LeadsResult => ({
  company: 'Acme',
  domain: 'acme.example',
  contacts: [
    {
      id: 'L1',
      name: 'Jane Doe',
      first_name: 'Jane',
      position: 'Chief Technology Officer',
      email: 'j•••@acme.example',
      verification_status: 'valid',
      quote: 'said Jane Doe, Chief Technology Officer at Acme',
      source: { id: 'S3', title: 'News', url, domain: 'news.example', published: null },
    },
  ],
  check: { candidates: 2, verified: 1 },
})

describe('LeadsCard', () => {
  it('shows the verified contact, its masked email, the check and the source', () => {
    render(<LeadsCard leads={leads('https://news.example/a')} />)
    expect(screen.getByText('Jane Doe')).toBeTruthy()
    expect(screen.getByText(/Chief Technology Officer · Acme/)).toBeTruthy()
    expect(screen.getByText(/j•••@acme\.example/)).toBeTruthy()
    expect(screen.getByText('Email valid')).toBeTruthy()
    expect(screen.getByText(/1 of 2 checked candidates verified/)).toBeTruthy()
    expect(screen.getByRole('link', { name: 'news.example' }).getAttribute('href')).toBe(
      'https://news.example/a',
    )
    expect(screen.getByText(/emails go to Sandbox mail only/)).toBeTruthy()
  })

  it('never links a non-web source', () => {
    render(<LeadsCard leads={leads('javascript:alert(1)')} />)
    expect(screen.queryByRole('link')).toBeNull()
  })
})
