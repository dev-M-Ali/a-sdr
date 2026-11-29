import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { EmailCard } from './EmailCard'
import { OutboxPage } from './OutboxPage'

const EMAIL = {
  id: 7,
  chat_id: '0b6f2c1e-1111-4222-8333-944455556666',
  created_at: '2026-11-29T10:00:00Z',
  to_email: 'sam@example.com',
  to_name: 'Sam Taylor',
  company: 'Acme',
  subject: 'Your new Ohio plants',
  body: 'Hi Sam,\n\nCongratulations.\n\nBest regards,\nThe SSI team',
  from: 'A-SDR for SSI',
}

const respond = (body: unknown, status = 200) =>
  vi.fn(() => Promise.resolve(new Response(JSON.stringify(body), { status })))

describe('EmailCard', () => {
  it('renders the email like an email and says it was sent to Sandbox mail', () => {
    render(<EmailCard email={EMAIL} outboxHref="#/outbox" />)
    expect(screen.getByText('A-SDR for SSI')).toBeTruthy()
    expect(screen.getByText('Sam Taylor <sam@example.com>')).toBeTruthy()
    expect(screen.getByText('Your new Ohio plants')).toBeTruthy()
    expect(screen.getByText('Sent to Sandbox mail · no real inbox reached')).toBeTruthy()
    expect(screen.getByRole('link', { name: 'Open Sandbox mail' }).getAttribute('href')).toBe('#/outbox')
  })
})

describe('OutboxPage', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('lists every email under the sandbox-mail notice; a row opens in place with its chat link', async () => {
    vi.stubGlobal('fetch', respond([EMAIL]))
    render(<OutboxPage ready />)
    expect(screen.getByRole('heading', { name: 'Sandbox mail' })).toBeTruthy()
    expect(screen.getByText(/instead of to real inboxes, so\s+nobody is contacted\. Sandbox mail is public/)).toBeTruthy()
    const [summary] = await screen.findAllByText('Your new Ohio plants') // the row's subject
    fireEvent.click(summary)
    const link = screen.getByRole('link', { name: 'Open the chat' })
    expect(link.getAttribute('href')).toBe(`#/chat/${EMAIL.chat_id}`)
  })

  it('has an empty state', async () => {
    vi.stubGlobal('fetch', respond([]))
    render(<OutboxPage ready />)
    expect(await screen.findByText(/No emails yet/)).toBeTruthy()
  })

  it('shows a friendly error with a retry', async () => {
    vi.stubGlobal('fetch', respond({ error_kind: 'unavailable', message: 'Try again soon.' }, 503))
    render(<OutboxPage ready />)
    expect(await screen.findByText('Try again soon.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'Try again' })).toBeTruthy()
  })

  it('waits for the backend before loading', () => {
    const fetch = respond([])
    vi.stubGlobal('fetch', fetch)
    render(<OutboxPage ready={false} />)
    expect(screen.getByText('Waiting for the agents to wake up…')).toBeTruthy()
    expect(fetch).not.toHaveBeenCalled()
  })
})
