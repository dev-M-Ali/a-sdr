import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'

const CHAT = '0b6f2c1e-1111-4222-8333-944455556666'

class FakeEventSource {
  static instances: FakeEventSource[] = []
  onmessage: ((event: MessageEvent<string>) => void) | null = null
  onerror: (() => void) | null = null
  closed = false
  url: string

  constructor(url: string) {
    this.url = url
    FakeEventSource.instances.push(this)
  }

  emit(event: object) {
    this.onmessage?.(new MessageEvent('message', { data: JSON.stringify(event) }))
  }

  close() {
    this.closed = true
  }
}

const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }))

function backend(overrides: { post?: () => Promise<Response>; search?: boolean } = {}) {
  return vi.fn((url: string, init?: RequestInit) => {
    if (url.endsWith('/health')) {
      return json({ status: 'ok', search: overrides.search ? 'configured' : 'missing' })
    }
    if (url.endsWith('/api/chats') && init?.method === 'POST') {
      return overrides.post ? overrides.post() : json({ chat_id: CHAT, run_id: 'r1' }, 202)
    }
    if (url.endsWith('/api/chats')) return json([])
    return Promise.reject(new TypeError('unexpected request'))
  })
}

const renderApp = () =>
  render(<App EventSourceImpl={FakeEventSource as unknown as typeof EventSource} />)

describe('App', () => {
  beforeEach(() => {
    FakeEventSource.instances = []
    window.location.hash = ''
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('explains the wait while the backend wakes, with sending disabled, then connects', async () => {
    vi.useFakeTimers()
    let awake = false
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) =>
        !awake
          ? Promise.reject(new TypeError('Failed to fetch'))
          : url.endsWith('/health')
            ? json({ status: 'ok' })
            : json([]),
      ),
    )
    renderApp()
    expect(screen.getByRole('heading', { name: 'A-SDR' })).toBeTruthy()
    expect(screen.getByRole('status').textContent).toContain('Waking up the agents')
    fireEvent.change(screen.getByRole('textbox', { name: 'Message A-SDR' }), {
      target: { value: 'Research Example Co' },
    })
    expect((screen.getByRole('button', { name: 'Send' }) as HTMLButtonElement).disabled).toBe(true)
    // No timers bell (so no Run) until the backend answers (M5-T8).
    expect(screen.queryByRole('button', { name: /timer/i })).toBeNull()

    awake = true
    await act(() => vi.advanceTimersByTimeAsync(3_000))
    expect(screen.getByText('Connected')).toBeTruthy()
    expect(screen.getByRole('button', { name: /timer/i })).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Send' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('opens a chat link once the backend is awake, loading until its events arrive', async () => {
    vi.useFakeTimers()
    window.location.hash = `#/chat/${CHAT}`
    let awake = false
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) =>
        !awake
          ? Promise.reject(new TypeError('Failed to fetch'))
          : url.endsWith('/health')
            ? json({ status: 'ok' })
            : json([]),
      ),
    )
    renderApp()
    expect(FakeEventSource.instances).toHaveLength(0) // no stream into a sleeping backend
    expect(screen.getByText('Loading this chat…')).toBeTruthy()
    expect(screen.queryByText('Research a prospect for SSI')).toBeNull()

    awake = true
    await act(() => vi.advanceTimersByTimeAsync(3_000))
    const stream = FakeEventSource.instances.at(-1)!
    expect(stream.url).toContain(`/api/chats/${CHAT}/events`)
    act(() => stream.emit({ id: 1, run_id: 'r1', type: 'user_message', text: 'Earlier question' }))
    expect(screen.getByText('Earlier question')).toBeTruthy()
    expect(screen.queryByText('Loading this chat…')).toBeNull()
  })

  it('sends a message, opens the chat and follows its run live', async () => {
    const fetchMock = backend()
    vi.stubGlobal('fetch', fetchMock)
    renderApp()
    await act(async () => {})
    expect(screen.getByText('Connected')).toBeTruthy()

    fireEvent.change(screen.getByRole('textbox', { name: 'Message A-SDR' }), {
      target: { value: 'What does SSI do?' },
    })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    })
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ text: 'What does SSI do?' })
    expect(window.location.hash).toBe(`#/chat/${CHAT}`)

    // Echoed at once, before the run reports back.
    expect(screen.getByText('What does SSI do?')).toBeTruthy()
    expect(screen.getByText('Starting…')).toBeTruthy()

    const stream = FakeEventSource.instances.at(-1)!
    expect(stream.url).toContain(`/api/chats/${CHAT}/events?after=0`)
    act(() => {
      stream.emit({ id: 1, run_id: 'r1', type: 'user_message', text: 'What does SSI do?' })
      stream.emit({ id: 2, run_id: 'r1', type: 'run_started' })
      stream.emit({ id: 3, run_id: 'r1', type: 'plan', steps: [{ title: 'Answer it', status: 'doing' }] })
      stream.emit({ type: 'text_delta', run_id: 'r1', text: 'SSI builds ' })
    })
    expect(screen.getByText('SSI builds')).toBeTruthy()
    expect(screen.getByText('Answer it')).toBeTruthy()
    expect(screen.getAllByText('What does SSI do?')).toHaveLength(1) // the echo gave way
    expect(screen.queryByText('Starting…')).toBeNull()
    expect((screen.getByRole('button', { name: 'Send' }) as HTMLButtonElement).disabled).toBe(true)

    act(() => {
      stream.emit({ id: 4, run_id: 'r1', type: 'message', text: 'SSI builds software.', partial: false })
      stream.emit({ id: 5, run_id: 'r1', type: 'run_finished', status: 'done' })
    })
    expect(screen.getByText('SSI builds software.')).toBeTruthy()
    expect(screen.getByRole('textbox', { name: 'Message A-SDR' })).toHaveProperty('value', '')
  })

  it('offers starter companies only when web search is configured', async () => {
    vi.stubGlobal('fetch', backend())
    const { unmount } = renderApp()
    await act(async () => {})
    expect(screen.getByText('Connected')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Research / })).toBeNull()
    unmount()

    const fetchMock = backend({ search: true })
    vi.stubGlobal('fetch', fetchMock)
    renderApp()
    await act(async () => {})
    const starters = screen.getAllByRole('button', { name: /^Research / })
    expect(starters).toHaveLength(2)
    await act(async () => {
      fireEvent.click(starters[0])
    })
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ text: starters[0].textContent })
  })

  it('shows a refusal in plain words and keeps the message', async () => {
    let refuse: (response: Response) => void = () => {}
    vi.stubGlobal(
      'fetch',
      backend({
        post: () => new Promise<Response>((resolve) => (refuse = resolve)),
      }),
    )
    renderApp()
    await act(async () => {})
    fireEvent.change(screen.getByRole('textbox', { name: 'Message A-SDR' }), {
      target: { value: 'Research Example Co' },
    })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    })
    // Echoed while the request is out, and the composer cleared...
    expect(screen.getByText('Starting…')).toBeTruthy()
    expect(screen.getByRole('textbox', { name: 'Message A-SDR' })).toHaveProperty('value', '')
    await act(async () => {
      const body = { error_kind: 'daily_limit', message: "Today's live demo runs are used up." }
      refuse(new Response(JSON.stringify(body), { status: 429 }))
    })
    // ...then, once refused, the echo goes and the message comes back to the composer.
    expect(screen.queryByText('Starting…')).toBeNull()
    expect(screen.getByRole('alert').textContent).toBe("Today's live demo runs are used up.")
    expect(screen.getByRole('textbox', { name: 'Message A-SDR' })).toHaveProperty(
      'value',
      'Research Example Co',
    )
  })

  it('toggles the chats sidebar', async () => {
    vi.stubGlobal('fetch', backend())
    renderApp()
    await act(async () => {})
    const toggle = screen.getByRole('button', { name: 'Hide chats' })
    expect(toggle.getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByRole('complementary', { name: 'Chats' })).toBeTruthy()
    fireEvent.click(toggle)
    expect(screen.queryByRole('complementary', { name: 'Chats' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Show chats' }).getAttribute('aria-expanded')).toBe(
      'false',
    )
  })

  it('never names the model an agent uses (D-032)', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    const { container } = renderApp()
    expect(container.textContent).not.toMatch(/sonnet|haiku|claude/i)
  })
})
